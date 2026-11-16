"""Shared IO helpers for the fixed Random Forest pipeline."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[2]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def versions():
    return {"sklearn": sklearn.__version__, "numpy": np.__version__,
            "pandas": pd.__version__, "joblib": joblib.__version__}


def load_data(path, features, target, classes):
    frame = pd.read_csv(path)
    missing = set(["row_id", target, *features]) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if frame.empty or frame["row_id"].isna().any() or frame["row_id"].duplicated().any():
        raise ValueError("Dataset is empty or contains missing/duplicate row IDs")
    x = frame[features].astype("float32")
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("Non-finite input features")
    if frame[target].isna().any() or set(frame[target]) != set(classes):
        raise ValueError("Unexpected or missing target classes")
    return frame, x, frame[target]
