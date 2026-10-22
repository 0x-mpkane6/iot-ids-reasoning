"""Summarize processed IoTID20 CSVs without modifying the dataset (stdlib only)."""
import argparse
import collections
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/iotid20.json")
    parser.add_argument("--output", type=Path, help="Default: processed directory/statistics.json")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    directory = ROOT / config["output_dir"]
    output = args.output or directory / "statistics.json"
    if output.resolve() in {(directory / name).resolve() for name in ["report.json", "train.csv", "validation.csv", "test.csv"]}:
        raise ValueError("Output must not overwrite source CSVs or preparation report")
    if output.suffix.lower() != ".json":
        raise ValueError("Output must be a JSON file")
    features, target = config["features"], config["target"]
    groups, all_ids = {}, set()
    split_reports = {}
    total_counts = collections.Counter()
    for split in ("train", "validation", "test"):
        path = directory / f"{split}.csv"
        print(f"Reading {path.name}...", flush=True)
        counts, invalid = collections.Counter(), collections.Counter()
        missing, nonnumeric, nonfinite = (collections.Counter() for _ in range(3))
        moments = {name: [0, 0.0, 0.0, math.inf, -math.inf] for name in features}
        record_seen, vector_seen, row_ids = set(), set(), set()
        duplicate_records = duplicate_vectors = duplicate_ids = overlapping_ids = rows = 0
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            expected = ["row_id", *features, target]
            if reader.fieldnames != expected:
                raise ValueError(f"Unexpected schema in {path}")
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed row in {path}")
                row_id = int(row["row_id"])
                duplicate_ids += row_id in row_ids
                overlapping_ids += row_id in all_ids
                row_ids.add(row_id)
                counts[row[target]] += 1
                rows += 1
                # Exact exported record comparison excludes row_id metadata.
                record = hashlib.sha256(json.dumps([row[name] for name in [*features, target]], separators=(",", ":")).encode()).digest()
                duplicate_records += record in record_seen
                record_seen.add(record)
                values = []
                valid_vector = True
                for name in features:
                    text = row[name].strip()
                    try:
                        if not text:
                            missing[name] += 1
                            raise ValueError("missing")
                        value = float(text)
                    except ValueError:
                        if text:
                            nonnumeric[name] += 1
                        invalid[name] += 1
                        valid_vector = False
                        continue
                    try:
                        value = struct.unpack("<f", struct.pack("<f", value))[0]
                    except OverflowError:
                        value = math.inf
                    if not math.isfinite(value):
                        nonfinite[name] += 1
                        invalid[name] += 1
                        valid_vector = False
                        continue
                    value = 0.0 if value == 0 else value
                    values.append(value)
                    stats = moments[name]
                    stats[0] += 1
                    delta = value - stats[1]
                    stats[1] += delta / stats[0]
                    stats[2] += delta * (value - stats[1])
                    stats[3], stats[4] = min(stats[3], value), max(stats[4], value)
                if valid_vector:
                    digest = hashlib.sha256(struct.pack(f"<{len(values)}f", *values)).digest()
                    duplicate_vectors += digest in vector_seen
                    vector_seen.add(digest)
                    group = groups.setdefault(digest, {"splits": set(), "labels": set(), "rows": 0})
                    group["splits"].add(split)
                    group["labels"].add(row[target])
                    group["rows"] += 1
        all_ids.update(row_ids)
        feature_statistics = {}
        for name, (n, mean, m2, low, high) in moments.items():
            feature_statistics[name] = {
                "finite_count": n, "min": low if n else None,
                "max": high if n else None, "mean": mean if n else None,
                "population_std": math.sqrt(max(0, m2 / n)) if n else None
            }
        checksum = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                checksum.update(chunk)
        split_reports[split] = {
            "path": str(path.relative_to(ROOT)), "file_bytes": path.stat().st_size,
            "sha256": checksum.hexdigest(), "samples": rows,
            "class_counts": dict(counts),
            "class_percentages": {label: count * 100 / rows for label, count in counts.items()} if rows else {},
            "missing_expected_classes": sorted(set(config["classes"]) - set(counts)),
            "unexpected_classes": sorted(set(counts) - set(config["classes"])),
            "missing_values": dict(missing), "non_numeric_values": dict(nonnumeric),
            "nonfinite_or_float32_overflow_values": dict(nonfinite),
            "invalid_values_total": sum(invalid.values()),
            "duplicate_records_excluding_row_id": duplicate_records,
            "repeated_float32_feature_vector_rows": duplicate_vectors,
            "duplicate_row_ids_within_split": duplicate_ids,
            "row_id_occurrences_in_previous_splits": overlapping_ids,
            "constant_features": [name for name, stats in feature_statistics.items() if stats["finite_count"] and stats["min"] == stats["max"]],
            "feature_statistics": feature_statistics
        }
        total_counts.update(counts)
    total = sum(total_counts.values())
    reference = directory / "report.json"
    preparation = json.loads(reference.read_text(encoding="utf-8")) if reference.exists() else {}
    result = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_count": len(features), "features": features, "target": target,
        "total_samples": total, "unique_row_ids": len(all_ids),
        "class_counts": dict(total_counts),
        "class_percentages": {label: count * 100 / total for label, count in total_counts.items()} if total else {},
        "actual_split_ratios": {name: stats["samples"] / total for name, stats in split_reports.items()} if total else {},
        "splits": split_reports,
        "float32_vector_audit": {
            "unique_vectors": len(groups),
            "cross_split_groups": sum(len(g["splits"]) > 1 for g in groups.values()),
            "rows_in_cross_split_groups": sum(g["rows"] for g in groups.values() if len(g["splits"]) > 1),
            "conflicting_label_groups": sum(len(g["labels"]) > 1 for g in groups.values()),
            "rows_in_conflicting_label_groups": sum(g["rows"] for g in groups.values() if len(g["labels"]) > 1)
        },
        "preparation_reference_not_reaudited": {key: preparation[key] for key in ["raw_rows", "retained_rows", "exact_raw_duplicate_rows_removed", "raw_sha256"] if key in preparation},
        "matches_preparation_sample_count": total == preparation.get("retained_rows") if preparation else None,
        "notes": [
            "Computed from current processed CSVs; dataset is never modified.",
            "Raw sample counts/deduplication, if present, are copied from preparation report, not independently rescanned.",
            "Vector equality/conflicts are evaluated after float32 conversion, excluding row_id and target.",
            "Repeated feature vectors are not necessarily duplicate original flow records.",
            "Population standard deviation uses finite float32 values; invalid values are reported, not imputed.",
            "No near-duplicate or independent capture-session audit is performed."
        ]
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "samples": total, "feature_count": len(features),
                      "split_samples": {k: v["samples"] for k, v in split_reports.items()},
                      "vector_audit": result["float32_vector_audit"]}, indent=2))


if __name__ == "__main__":
    main()
