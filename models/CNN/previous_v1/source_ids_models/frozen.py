"""Protect explicitly accepted baseline artifacts from accidental overwrite."""
from pathlib import Path

from scripts.RandomForest.common import ROOT, read_json, sha256

LOCK = ROOT / "configs/baselines.lock.json"


def is_frozen(name):
    return LOCK.exists() and read_json(LOCK).get("models", {}).get(name, {}).get("frozen", False)


def protect_output(name, output, category, overwrite=False):
    base = ROOT / ("models" if category == "train" else "evaluation") / name
    if is_frozen(name) and Path(output).resolve() == base.resolve() and not overwrite:
        raise ValueError(
            f"{name} is a frozen baseline. Use a different --output-dir for experiments, "
            "or explicitly pass --overwrite-frozen to replace the accepted baseline."
        )


def verify_frozen(name):
    lock = read_json(LOCK)
    entry = lock["models"][name]
    for relative, expected in {**lock["data_files"], **entry["files"]}.items():
        path = ROOT / relative
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Frozen baseline mismatch for {name}: {relative}")
    return entry
