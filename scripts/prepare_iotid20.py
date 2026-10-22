"""Prepare fixed-feature IoTID20 splits using only the Python standard library.

Run: python3 scripts/prepare_iotid20.py
Row IDs are zero-based data-row positions in the original CSV (header excluded).
"""

import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import struct


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/iotid20.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    features, target = config["features"], config["target"]
    ratios = config["split"]
    if set(ratios) != {"train", "validation", "test"} or not math.isclose(sum(ratios.values()), 1):
        raise ValueError("Split must contain train/validation/test ratios summing to one")
    if any(v <= 0 for v in ratios.values()) or len(features) != len(set(features)):
        raise ValueError("Ratios must be positive and feature names unique")
    if set(features) & {"Flow_ID", "Src_IP", "Dst_IP", "Timestamp", "Label", "Cat", "Sub_Cat"}:
        raise ValueError("Identifiers or labels must not be input features")
    expected = {"invalid_numeric_policy": "replace_with_zero", "duplicate_policy": "keep_first_exact_raw_record", "conflicting_labels_policy": "keep_in_same_split", "split_strategy": "group_by_cleaned_float32_features_greedy_class_balance", "numeric_dtype": "float32"}
    for key, value in expected.items():
        if config[key] != value:
            raise ValueError(f"Unsupported {key}: {config[key]}")
    source = ROOT / config["raw_path"]
    invalid = collections.Counter()
    raw_counts = collections.Counter()
    groups = {}
    raw_seen = set()
    retained_counts = collections.Counter()
    constant_values = {}
    nonconstant = set()

    def numeric_values(row, count_invalid=False):
        values = []
        for name in features:
            try:
                value = float(row[name])
                if not math.isfinite(value):
                    raise ValueError("Non-finite")
                # Canonicalize BEFORE grouping, matching the model's input dtype.
                value = struct.unpack("<f", struct.pack("<f", value))[0]
                if not math.isfinite(value):
                    raise ValueError("Float32 overflow")
            except (ValueError, TypeError, OverflowError):
                if count_invalid:
                    invalid[name] += 1
                value = 0.0
            values.append(0.0 if value == 0 else value)
        return values

    print("Scanning full-record duplicates and grouping cleaned feature vectors...", flush=True)
    total = 0
    with source.open(newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(features + [target]) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("Duplicate column names in raw CSV")
        candidates = [name for name in reader.fieldnames if name not in config["excluded_columns"]]
        if candidates != features:
            raise ValueError("Configured full feature list does not match raw CSV column order")
        for row_id, row in enumerate(reader):
            label = row[target]
            if label not in config["classes"]:
                raise ValueError(f"Unexpected label at row {row_id}: {label}")
            raw_counts[label] += 1
            total += 1
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV record at row {row_id}")
            raw_digest = hashlib.sha256(json.dumps(list(row.values()), separators=(",", ":")).encode()).digest()
            if raw_digest in raw_seen:
                continue
            raw_seen.add(raw_digest)
            values = numeric_values(row, True)
            for name, value in zip(features, values):
                if name not in constant_values:
                    constant_values[name] = value
                elif constant_values[name] != value:
                    nonconstant.add(name)
            digest = hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).digest()
            if digest not in groups:
                groups[digest] = {"rows": [], "counts": collections.Counter()}
            groups[digest]["rows"].append(row_id)
            groups[digest]["counts"][label] += 1
            retained_counts[label] += 1

    rng = random.Random(config["seed"])
    assignment = {}
    split_counts = {name: collections.Counter() for name in ratios}
    ordered_groups = list(groups.values())
    rng.shuffle(ordered_groups)
    ordered_groups.sort(key=lambda group: len(group["rows"]), reverse=True)
    # Minimize the incremental squared class-count error, normalized by each
    # class's total. Largest groups are allocated first; ties use the seed.
    for group in ordered_groups:
        candidates = list(ratios)
        rng.shuffle(candidates)
        def cost(split):
            return sum(
                (2 * (split_counts[split][label] - ratios[split] * retained_counts[label]) * count + count * count)
                / (retained_counts[label] ** 2)
                for label, count in group["counts"].items()
            )
        split = min(candidates, key=cost)
        split_counts[split].update(group["counts"])
        assignment.update((row_id, split) for row_id in group["rows"])
    for split, counts in split_counts.items():
        if any(counts[label] == 0 for label in config["classes"]):
            raise ValueError(f"Group split produced a missing class in {split}")

    output_dir, split_dir = ROOT / config["output_dir"], ROOT / config["split_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    split_dir.mkdir(parents=True, exist_ok=True)
    print("Writing train/validation/test CSV files...", flush=True)
    from contextlib import ExitStack
    with ExitStack() as stack:
        writers, index_writers = {}, {}
        for split in ratios:
            writers[split] = csv.writer(stack.enter_context((output_dir / f"{split}.csv").open("w", newline="")), lineterminator="\n")
            writers[split].writerow(["row_id", *features, target])
            index_writers[split] = csv.writer(stack.enter_context((split_dir / f"{split}_indices.csv").open("w", newline="")), lineterminator="\n")
            index_writers[split].writerow(["row_id", target])
        reader = csv.DictReader(stack.enter_context(source.open(newline="")))
        for row_id, row in enumerate(reader):
            if row_id in assignment:
                split = assignment[row_id]
                writers[split].writerow([row_id, *numeric_values(row), row[target]])
                index_writers[split].writerow([row_id, row[target]])

    source_hash = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            source_hash.update(chunk)
    report = {
        "dataset_version": "iotid20-full79-float32-grouped-v1",
        "feature_count": len(features),
        "excluded_columns": config["excluded_columns"],
        "numeric_dtype": config["numeric_dtype"],
        "config": config, "raw_sha256": source_hash.hexdigest(),
        "raw_rows": total, "raw_class_counts": dict(raw_counts),
        "retained_class_counts": dict(retained_counts),
        "exact_raw_duplicate_rows_removed": total - len(raw_seen),
        "unique_feature_vectors": len(groups),
        "repeated_feature_vector_rows_kept": len(assignment) - len(groups),
        "conflicting_feature_vector_groups_kept": sum(len(g["counts"]) > 1 for g in groups.values()),
        "rows_in_conflicting_groups_kept": sum(len(g["rows"]) for g in groups.values() if len(g["counts"]) > 1),
        "largest_feature_group_rows": max(len(g["rows"]) for g in groups.values()),
        "retained_rows": len(assignment), "total_rows_excluded": total - len(assignment),
        "invalid_values_replaced_by_zero": dict(invalid),
        "constant_features_in_retained_data": sorted(set(features) - nonconstant),
        "split_class_counts": split_counts,
        "split_rows": {name: sum(counts.values()) for name, counts in split_counts.items()},
        "actual_split_ratios": {name: sum(counts.values()) / len(assignment) for name, counts in split_counts.items()},
        "actual_split_ratios_by_class": {name: {label: counts[label] / retained_counts[label] for label in config["classes"]} for name, counts in split_counts.items()},
        "notes": [
            "Seeded greedy group split targeting 80/10/10 per class; exact proportions are not guaranteed.",
            "Only full original CSV records matching every parsed field are deduplicated, before numeric cleaning.",
            f"All records with identical cleaned float32 {len(features)}-feature vectors stay in one split, including conflicting labels.",
            "Grouping and exported feature values use float32; no feature ranking or constant-column removal.",
            "This regenerated split replaces the old UMF26 split; old model metrics are not directly comparable.",
            "This is not session-independent evaluation and does not eliminate near-duplicate leakage.",
            "No scaler, feature ranking, or resampling is fitted here.",
            "row_id is metadata and MUST be excluded from model inputs.",
            "Output rows remain in source order; shuffle training batches if needed."
        ]
    }
    report_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    (split_dir / "report.json").write_text(report_text, encoding="utf-8")
    (output_dir / "report.json").write_text(report_text, encoding="utf-8")
    print(json.dumps({key: report[key] for key in ["raw_rows", "retained_rows", "exact_raw_duplicate_rows_removed", "conflicting_feature_vector_groups_kept", "largest_feature_group_rows", "invalid_values_replaced_by_zero", "split_rows", "actual_split_ratios", "split_class_counts"]}, indent=2))


if __name__ == "__main__":
    main()
