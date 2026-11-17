"""Adapter wiring this repo's trained IDS bundles and IoTID20 flows into the reasoning pipeline."""
from __future__ import annotations

import csv
import os
import shutil
import zipfile
from pathlib import Path

import numpy as np

from ..context import AttackContext
from ..features import Normalizer

MODEL_BUNDLES = {
    "RandomForest": "models/RandomForest/RandomForest.joblib",
    "DecisionTree": "models/DecisionTree/DecisionTree.joblib",
    "KNN": "models/KNN/KNN.joblib",
    "CNN": "models/CNN/CNN.pt",
    "LSTM": "models/LSTM/LSTM.pt",
    "CNN_LSTM": "models/CNN_LSTM/CNN_LSTM.pt",
}

_CONTEXTS: dict[str, AttackContext] = {
    "normal": AttackContext(
        label="Normal",
        description="Benign IoT traffic consistent with the learned baseline.",
        default_mitigations=(),
    ),
    "dos": AttackContext(
        label="DoS",
        description=("Denial-of-Service: a source floods the IoT device/gateway "
                     "to exhaust CPU, sockets or bandwidth."),
        default_mitigations=("Enable SYN cookies", "Apply rate-limiting",
                             "Block the offending IP address"),
    ),
    "mirai": AttackContext(
        label="Mirai",
        description=("Mirai IoT botnet: compromised devices (often weak/default "
                     "credentials) generate coordinated floods or scanning under "
                     "command-and-control."),
        default_mitigations=("Quarantine/isolate the infected device",
                             "Block command-and-control (C2) traffic",
                             "Reset default credentials and update firmware",
                             "Apply egress filtering on the gateway"),
    ),
    "scan": AttackContext(
        label="Scan",
        description=("Network/port scanning reconnaissance: abnormal connection "
                     "surges and sequential port probing to map exposed services."),
        default_mitigations=("Apply dynamic firewall rules",
                             "Enable scan-throttling",
                             "Close unused ports and disable unused services"),
    ),
    "mitm arp spoofing": AttackContext(
        label="MITM ARP Spoofing",
        description=("ARP spoofing man-in-the-middle: forged ARP replies poison "
                     "the cache to intercept or alter LAN traffic."),
        default_mitigations=("Enable Dynamic ARP Inspection (DAI)",
                             "Pin static ARP entries for critical hosts",
                             "Enable switch port security",
                             "Alert on duplicate MAC/IP bindings"),
    ),
}


def describe(label: str) -> AttackContext:
    """IoTID20 context resolver R(y_t) to inject into SemanticIDSPipeline."""
    key = label.strip().lower()
    if key in _CONTEXTS:
        return _CONTEXTS[key]
    return AttackContext(
        label=label,
        description=f"Unrecognized IoTID20 anomaly '{label}'. Investigate manually.",
        default_mitigations=("Isolate the host", "Escalate for human review"),
    )


def identity_normalizer(n_features: int) -> Normalizer:
    """A no-op normalizer: the trained IDS models expect RAW features (scaling=none)."""
    return Normalizer(mu=np.zeros(n_features), sigma=np.ones(n_features))


def load_bundle(bundle_path: str | Path):
    """Load a trained IDS bundle {model, features, target, classes, metadata}.

    sklearn models (.joblib) load directly; PyTorch checkpoints (.pt) are wrapped
    via the repo's scripts.ids_models.runtime so they expose predict_proba/classes_.
    Load only trusted bundles: joblib/torch unpickle arbitrary objects (code-exec vector).
    """
    path = Path(bundle_path)
    if path.suffix == ".pt":
        bundle = _load_torch_bundle(path)
    else:
        import joblib

        bundle = joblib.load(path)
    required = {"model", "features", "target", "classes"}
    missing = required - set(bundle)
    if missing:
        raise ValueError(f"not an IDS bundle; missing keys: {sorted(missing)}")
    model = bundle["model"]
    if not hasattr(model, "classes_"):
        model.classes_ = np.asarray(bundle["classes"])
    return bundle


def _load_torch_bundle(path: Path):
    import importlib
    import sys

    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    runtime = importlib.import_module("scripts.ids_models.runtime")
    return runtime.load_bundle(path)


def ensure_test_csv(processed_dir: str | Path,
                    archive_name: str = "IoTID20-79-feat.zip",
                    member: str = "IoTID20-79-feat/test.csv") -> Path:
    """Return the processed test.csv, extracting it from the shipped zip if absent."""
    processed = Path(processed_dir)
    csv_path = processed / "test.csv"
    if csv_path.exists():
        return csv_path
    archive = processed / archive_name
    if not archive.exists():
        raise FileNotFoundError(f"missing both {csv_path} and {archive}")
    tmp = csv_path.with_suffix(".tmp")
    try:
        with zipfile.ZipFile(archive) as zf, zf.open(member) as src, tmp.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1 << 20)
        os.replace(tmp, csv_path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return csv_path


def read_rows(csv_path: str | Path, features: list[str], limit: int = 10,
              offset: int = 0) -> list[tuple[np.ndarray, str, str]]:
    """Read (feature_vector, true_label 'Cat', row_id) tuples from a processed CSV."""
    rows: list[tuple[np.ndarray, str, str]] = []
    with Path(csv_path).open(newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(features) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{csv_path} is missing feature columns: {sorted(missing)}")
        for i, record in enumerate(reader):
            if i < offset:
                continue
            if len(rows) >= limit:
                break
            try:
                vec = np.array([float(record[f]) for f in features], dtype="float32")
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"bad numeric value in row {record.get('row_id', i)}: {exc}") from exc
            rows.append((vec, record.get("Cat", "?"), record.get("row_id", str(i))))
    return rows
