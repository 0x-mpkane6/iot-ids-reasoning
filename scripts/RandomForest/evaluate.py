"""Evaluate a saved RF; export numerical inputs for future report figures."""
import argparse
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, average_precision_score,
                             classification_report, confusion_matrix,
                             precision_recall_curve, roc_auc_score, roc_curve)

from common import ROOT, load_data, sha256, versions, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "models/RandomForest/RandomForest.joblib")
    parser.add_argument("--split", choices=["validation", "test"], default="test")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evaluation/RandomForest")
    parser.add_argument("--attack-threshold", type=float, default=0.5)
    parser.add_argument("--overwrite-frozen", action="store_true")
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(ROOT))
    from scripts.ids_models.frozen import protect_output
    protect_output("RandomForest", args.output_dir, "evaluate", args.overwrite_frozen)
    if not 0 <= args.attack_threshold <= 1:
        parser.error("attack threshold must be between 0 and 1")
    bundle = joblib.load(args.model)
    model, features, metadata = bundle["model"], bundle["features"], bundle["metadata"]
    if versions() != metadata["versions"]:
        raise RuntimeError("Library versions differ from training; use the saved training environment")
    if model.classes_.tolist() != bundle["classes"]:
        raise ValueError("Model classes do not match bundle metadata")
    labels = metadata["report_class_order"]
    path = ROOT / metadata["data_config"]["output_dir"] / f"{args.split}.csv"
    frame, x, y = load_data(path, features, bundle["target"], labels)
    started = time.perf_counter()
    probabilities = model.predict_proba(x)
    seconds = time.perf_counter() - started
    predicted = model.classes_[probabilities.argmax(axis=1)]
    normal_index = model.classes_.tolist().index(metadata["normal_class"])
    score = 1 - probabilities[:, normal_index]
    actual_attack = (y.to_numpy() != metadata["normal_class"]).astype(int)
    predicted_attack = (score >= args.attack_threshold).astype(int)
    report = classification_report(y, predicted, labels=labels, output_dict=True, zero_division=0)
    cm = confusion_matrix(y, predicted, labels=labels)
    binary_cm = confusion_matrix(actual_attack, predicted_attack, labels=[0, 1])
    output = args.output_dir / args.split
    output.mkdir(parents=True, exist_ok=True)
    matrix = pd.DataFrame(cm, index=labels, columns=labels)
    matrix.index.name = "actual_class"
    matrix.to_csv(output / "confusion_matrix.csv")
    normalized = matrix.div(matrix.sum(axis=1), axis=0)
    normalized.to_csv(output / "confusion_matrix_normalized.csv")
    pd.DataFrame(binary_cm, index=["Normal", "Attack"], columns=["Normal", "Attack"]).rename_axis("actual_class").to_csv(output / "binary_confusion_matrix.csv")
    pd.DataFrame([{"class": label, **report[label]} for label in labels]).to_csv(output / "per_class_metrics.csv", index=False)
    predictions = pd.DataFrame({"row_id": frame["row_id"], "actual_class": y,
                                "predicted_class": predicted, "attack_score": score,
                                "actual_attack": actual_attack, "predicted_attack": predicted_attack})
    for index, label in enumerate(model.classes_):
        predictions[f"probability_{label}"] = probabilities[:, index]
    predictions.to_csv(output / "predictions.csv", index=False)
    summary = {
        "accuracy": accuracy_score(y, predicted), "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
        "normal_false_positive_rate_argmax": float(np.mean(predicted[actual_attack == 0] != metadata["normal_class"])),
        "normal_false_positive_rate_threshold": float(binary_cm[0, 1] / binary_cm[0].sum()),
        "attack_recall_threshold": float(binary_cm[1, 1] / binary_cm[1].sum()),
        "binary_roc_auc": roc_auc_score(actual_attack, score),
        "binary_average_precision": average_precision_score(actual_attack, score),
        "predict_proba_batch_seconds": seconds,
        "batch_amortized_ms_per_row": 1000 * seconds / len(y)
    }
    pd.DataFrame([{"split": args.split, "rows": len(y), **summary}]).to_csv(output / "summary.csv", index=False)
    curve_metrics = {}
    roc_rows, pr_rows = [], []
    curves = [("Attack_binary", actual_attack, score)] + [
        (label, (y.to_numpy() == label).astype(int), probabilities[:, index])
        for index, label in enumerate(model.classes_)
    ]
    for label, truth, probability in curves:
        fpr, tpr, thresholds = roc_curve(truth, probability)
        roc_rows.extend({"class": label, "false_positive_rate": f, "true_positive_rate": t,
                         "threshold": threshold} for f, t, threshold in zip(fpr, tpr, thresholds))
        precision, recall, thresholds = precision_recall_curve(truth, probability)
        pr_rows.extend({"class": label, "precision": p, "recall": r,
                        "threshold": thresholds[i] if i < len(thresholds) else None}
                       for i, (p, r) in enumerate(zip(precision, recall)))
        curve_metrics[label] = {"roc_auc": roc_auc_score(truth, probability),
                                "average_precision": average_precision_score(truth, probability)}
    pd.DataFrame(roc_rows).to_csv(output / "roc_curves.csv", index=False)
    pd.DataFrame(pr_rows).to_csv(output / "precision_recall_curves.csv", index=False)
    pd.DataFrame({"feature": features, "importance": model.feature_importances_}).sort_values("importance", ascending=False).to_csv(output / "feature_importance.csv", index=False)
    write_json(output / "metrics.json", {
        "split": args.split, "rows": len(y), "summary": summary,
        "classification_report": report, "curve_metrics": curve_metrics,
        "confusion_matrix_labels": labels, "confusion_matrix_rows_actual_columns_predicted": cm.tolist(),
        "binary_labels": ["Normal", "Attack"], "binary_confusion_matrix": binary_cm.tolist(),
        "attack_threshold": args.attack_threshold, "model_sha256": sha256(args.model),
        "evaluation_csv_sha256": sha256(path), "training_metadata": metadata,
        "versions": versions(),
        "notes": ["Evaluation only: model is loaded and never fitted.",
                  "ROC/PR per class use one-vs-rest; ROC CSV starts with an infinite threshold.",
                  "PR CSV last endpoint has no threshold. Average precision is not trapezoidal PR-AUC.",
                  "Feature importance is impurity-based, not a causal explanation.",
                  "RF probabilities are uncalibrated. Choose thresholds using validation, not test.",
                  "Batch timing is not single-flow latency or gateway realtime performance."]
    })
    print(f"{args.split}: accuracy={summary['accuracy']:.4f}, macro-F1={summary['macro_f1']:.4f}")
    print(f"Saved evaluation tables to {output}")


if __name__ == "__main__":
    main()
