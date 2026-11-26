"""Plot one 2x3 figure from the saved IoTID20 test confusion matrices."""
import argparse
import json
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "iot-ids-matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[2]
MODELS = {
    "DecisionTree": "Decision Tree (DT)",
    "RandomForest": "Random Forest (RF)",
    "KNN": "K-Nearest Neighbors (KNN)",
    "CNN": "CNN",
    "LSTM": "LSTM",
    "CNN_LSTM": "CNN-LSTM",
}


def load_matrices(evaluation_dir, labels):
    matrices, sample_counts, hashes = {}, None, set()
    for model in MODELS:
        folder = evaluation_dir / model / "test"
        frame = pd.read_csv(folder / "confusion_matrix.csv", index_col=0)
        if (not frame.index.is_unique or not frame.columns.is_unique
                or set(frame.index) != set(labels) or set(frame.columns) != set(labels)):
            raise ValueError(f"Unexpected class labels: {model}")
        matrix = frame.loc[labels, labels].to_numpy(dtype=float)
        if (not np.isfinite(matrix).all() or (matrix < 0).any()
                or not np.equal(matrix, np.floor(matrix)).all()):
            raise ValueError(f"Expected finite nonnegative integer counts: {model}")
        matrix = matrix.astype(np.int64)
        counts = matrix.sum(axis=1)
        if (counts == 0).any() or (sample_counts is not None and
                                  not np.array_equal(counts, sample_counts)):
            raise ValueError(f"Test class counts differ between models: {model}")
        sample_counts = counts
        metrics = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
        if (metrics["split"] != "test" or metrics["rows"] != int(matrix.sum()) or
                not np.isclose(np.trace(matrix) / matrix.sum(), metrics["summary"]["accuracy"])):
            raise ValueError(f"Test metrics do not match matrix: {model}")
        if metrics.get("evaluation_csv_sha256"):
            hashes.add(metrics["evaluation_csv_sha256"])
        matrices[model] = matrix
    if len(hashes) > 1:
        raise ValueError("Models were evaluated on different test CSV files")
    return matrices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, default=ROOT / "evaluation")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures")
    parser.add_argument("--data-config", type=Path, default=ROOT / "configs/iotid20.json")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    if args.dpi <= 0:
        parser.error("dpi must be positive")

    labels = json.loads(args.data_config.read_text(encoding="utf-8"))["classes"]
    matrices = load_matrices(args.evaluation_dir, labels)
    short_labels = ["Normal", "DoS", "Mirai", "Scan", "MITM / ARP"]
    cmap = LinearSegmentedColormap.from_list(
        "academic_teal", ["#f4f7f8", "#d6e7e9", "#85b5b9", "#397e88", "#184551"]
    )
    sns.set_theme(style="white", context="paper", font="DejaVu Sans")
    plt.rcParams.update({"font.size": 10, "axes.titleweight": "semibold"})
    fig, axes = plt.subplots(2, 3, figsize=(18, 11.3))
    fig.subplots_adjust(left=0.105, right=0.9, bottom=0.12, top=0.87,
                        wspace=0.36, hspace=0.47)

    for ax, (model, matrix) in zip(axes.flat, matrices.items()):
        row_percent = 100 * matrix / matrix.sum(axis=1, keepdims=True)
        counts = np.array([[f"{value:,}" for value in row] for row in matrix])
        sns.heatmap(row_percent, ax=ax, cmap=cmap, vmin=0, vmax=100,
                    annot=counts, fmt="", cbar=False, linewidths=0.8,
                    linecolor="#ffffff", square=True,
                    annot_kws={"fontsize": 9, "fontweight": "medium"})
        for annotation, percent in zip(ax.texts, row_percent.flat):
            annotation.set_color("white" if percent >= 55 else "#263b46")
        accuracy = 100 * np.trace(matrix) / matrix.sum()
        ax.set_title(f"{MODELS[model]}   |   Accuracy {accuracy:.2f}%", pad=13, fontsize=11)
        ax.set_xticklabels(short_labels, rotation=30, ha="right", rotation_mode="anchor")
        ax.set_yticklabels(short_labels, rotation=0)
        ax.tick_params(axis="both", length=0, labelsize=9)
        ax.set_xlabel("Predicted class", labelpad=7)
        ax.set_ylabel("Actual class" if ax in axes[:, 0] else "", labelpad=9)

    cax = fig.add_axes((0.925, 0.19, 0.014, 0.59))
    colorbar = fig.colorbar(ScalarMappable(norm=Normalize(0, 100), cmap=cmap), cax=cax)
    colorbar.set_label("Share within actual class (%)", rotation=270, labelpad=17)
    colorbar.outline.set_visible(False)
    fig.suptitle("IoTID20 | Test-set confusion matrices", x=0.105, y=0.96,
                 ha="left", fontsize=19, fontweight="bold", color="#193744")
    fig.text(0.105, 0.925,
             "Six IDS models · 46,194 test flows each · Cell labels are flow counts; color shows row percentage",
             ha="left", fontsize=10.5, color="#556873")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "all_models_confusion_matrix_test.png"
    fig.savefig(path, dpi=args.dpi, facecolor="white")
    plt.close(fig)
    print(f"Verified {len(matrices)} test matrices; {int(next(iter(matrices.values())).sum()):,} samples per model.")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
