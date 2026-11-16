"""Protect explicitly accepted baseline artifacts from accidental overwrite."""
from pathlib import Path

from scripts.RandomForest.common import ROOT, read_json, sha256

LOCK = ROOT / "configs/baselines.lock.json"
CONFIG_LOCK = ROOT / "configs/model_configs.lock.json"


def verify_model_config(name, config_path):
    """Keep canonical recipes fixed across datasets; custom configs are experiments."""
    if not CONFIG_LOCK.exists():
        return
    entry = read_json(CONFIG_LOCK)["models"][name]
    canonical = ROOT / entry["config_file"]
    if Path(config_path).resolve() != canonical.resolve():
        return
    if sha256(canonical) != entry["sha256"] or read_json(canonical) != entry["parameters"]:
        raise ValueError(f"Locked model config changed: {canonical}. Use a separate config file for experiments.")
    for relative, expected in entry["implementation_sha256"].items():
        if sha256(ROOT / relative) != expected:
            raise ValueError(f"Locked training implementation changed: {relative}")
    from scripts.RandomForest.common import versions
    current = versions()
    if "torch" in entry["library_versions"]:
        import torch
        current["torch"] = str(torch.__version__)
    if current != entry["library_versions"]:
        raise ValueError("Library versions differ from the locked training recipe")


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
