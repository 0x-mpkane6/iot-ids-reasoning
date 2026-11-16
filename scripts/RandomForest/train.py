"""Fit Random Forest on train only and export an inference bundle."""
import argparse
import time

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from common import ROOT, load_data, read_json, sha256, versions, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-config", type=str, default=str(ROOT / "configs/iotid20.json"))
    parser.add_argument("--model-config", type=str, default=str(ROOT / "configs/rf.json"))
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "models/RandomForest"))
    parser.add_argument("--overwrite-frozen", action="store_true")
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts.ids_models.frozen import protect_output, verify_model_config
    protect_output("RandomForest", args.output_dir, "train", args.overwrite_frozen)
    verify_model_config("RandomForest", args.model_config)
    from pathlib import Path
    data_config, parameters = read_json(args.data_config), read_json(args.model_config)
    features, target = data_config["features"], data_config["target"]
    path = ROOT / data_config["output_dir"] / "train.csv"
    frame, x, y = load_data(path, features, target, data_config["classes"])
    print(f"Training RF: {len(frame):,} rows, {len(features)} features", flush=True)
    model = RandomForestClassifier(**parameters)
    started = time.perf_counter()
    model.fit(x, y)
    seconds = time.perf_counter() - started
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    model_path = output / "RandomForest.joblib"
    metadata = {
        "model": "RandomForestClassifier", "parameters": model.get_params(),
        "data_config": data_config, "features": features, "target": target,
        "classes": model.classes_.tolist(), "report_class_order": data_config["classes"],
        "normal_class": "Normal", "input_dtype": "float32", "versions": versions(),
        "training_rows": len(frame), "training_class_counts": y.value_counts().to_dict(),
        "train_seconds": seconds, "train_csv_sha256": sha256(path),
        "preprocessing": {"invalid_numeric_values": "replace_with_zero upstream",
                          "scaling": "none", "metadata_excluded": ["row_id"]},
        "notes": ["Fit uses train only; validation/test are not loaded.",
                  "Probabilities are uncalibrated; attack_score = 1 - P(Normal)."]
    }
    joblib.dump({"model": model, "features": features, "target": target,
                 "classes": model.classes_.tolist(), "metadata": metadata}, model_path, compress=3)
    restored = joblib.load(model_path)
    np.testing.assert_array_equal(model.predict(x.iloc[:32]), restored["model"].predict(x.iloc[:32]))
    metadata["model_file_bytes"] = model_path.stat().st_size
    metadata["model_sha256"] = sha256(model_path)
    write_json(output / "training.json", metadata)
    print(f"Trained in {seconds:.2f}s; saved {model_path}")


if __name__ == "__main__":
    main()
