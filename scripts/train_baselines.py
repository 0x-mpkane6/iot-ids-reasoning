"""Train and evaluate the six IDS baselines sequentially."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["RandomForest", "DecisionTree", "KNN", "CNN", "LSTM", "CNN_LSTM"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=MODELS, default=MODELS)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from scripts.ids_models.frozen import is_frozen, verify_frozen
    for name in args.models:
        if is_frozen(name):
            verify_frozen(name)
            print(f"{name}: frozen baseline verified; reusing saved model and evaluation.", flush=True)
            continue
        for script, extra in [("train", []), ("evaluate", ["--split", "validation"]), ("evaluate", ["--split", "test"])]:
            subprocess.run([sys.executable, str(ROOT / "scripts" / name / f"{script}.py"), *extra], cwd=ROOT, check=True)
    # Use JSON for complete results and CSV for plotting the comparison table.
    import pandas as pd
    results = []
    for name in args.models:
        for split in ("validation", "test"):
            path = ROOT / "evaluation" / name / split / "metrics.json"
            metrics = json.loads(path.read_text())
            results.append({"model": name, "split": split, "rows": metrics["rows"],
                            "train_seconds": metrics["training_metadata"]["train_seconds"],
                            "model_file_bytes": (ROOT / "models" / name / f"{name}.{'pt' if name in ['CNN', 'LSTM', 'CNN_LSTM'] else 'joblib'}").stat().st_size,
                            **metrics["summary"]})
    output = ROOT / "evaluation"
    pd.DataFrame(results).to_csv(output / "baselines_summary.csv", index=False)
    (output / "baselines_summary.json").write_text(json.dumps(results, indent=2) + "\n")
    print(pd.DataFrame(results)[["model", "split", "accuracy", "macro_f1"]].to_string(index=False))


if __name__ == "__main__":
    main()
