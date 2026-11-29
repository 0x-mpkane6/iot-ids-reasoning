"""Plot one landscape 2x3 figure from saved test confusion matrices."""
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
    "DecisionTree": "DT",
    "RandomForest": "RF",
    "KNN": "KNN",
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
    short_labels = ["Normal", "DoS", "Mirai", "Scan", "MITM"]
    cmap = LinearSegmentedColormap.from_list(
        "academic_teal", ["#f4f7f8", "#d6e7e9", "#85b5b9", "#397e88", "#184551"]
    )
    sns.set_theme(style="white", context="paper", font="DejaVu Sans")
    # The figure keeps the 11.7 in width of the portrait version, so at a 16 cm
    # report text width it is still scaled by ~0.54. A 13 pt source label
    # therefore lands near 7 pt on the page, the floor for this figure family.
    plt.rcParams.update({"font.size": 13, "axes.titleweight": "semibold"})
    fig, axes = plt.subplots(2, 3, figsize=(11.7, 9.0))
    fig.subplots_adjust(left=0.085, right=0.86, bottom=0.105, top=0.93,
                        wspace=0.10, hspace=0.40)

    for ax, (model, matrix) in zip(axes.flat, matrices.items()):
        row_percent = 100 * matrix / matrix.sum(axis=1, keepdims=True)
        # Compact high counts keep every cell readable when the whole 2x3
        # figure is reduced to the report text width. Exact values remain in CSV.
        counts = np.array([[
            f"{value / 1000:.1f}k" if value >= 1000 else f"{value:,}"
            for value in row
        ] for row in matrix])
        sns.heatmap(row_percent, ax=ax, cmap=cmap, vmin=0, vmax=100,
                    annot=counts, fmt="", cbar=False, linewidths=0.6,
                    linecolor="#ffffff", square=True,
                    annot_kws={"fontsize": 13, "fontweight": "medium"})
        for annotation, percent in zip(ax.texts, row_percent.flat):
            annotation.set_color("white" if percent >= 55 else "#263b46")
        accuracy = 100 * np.trace(matrix) / matrix.sum()
        ax.set_title(f"{MODELS[model]}  |  {accuracy:.2f}%", pad=9, fontsize=16)
        ax.set_xticklabels(short_labels, rotation=28, ha="right", rotation_mode="anchor")
        ax.set_yticklabels(short_labels, rotation=0)
        ax.tick_params(axis="both", length=0, labelsize=13)
        # Only the first column carries class names; repeating them in columns
        # 2-3 pushes them into the previous panel once the gap is this narrow.
        if ax.get_subplotspec().colspan.start > 0:
            ax.tick_params(labelleft=False)
        ax.set_xlabel("")
        ax.set_ylabel("")

    fig.supxlabel("Predicted class", y=0.028, fontsize=14)
    fig.supylabel("Actual class", x=0.012, fontsize=14)
    cax = fig.add_axes((0.875, 0.30, 0.012, 0.40))
    colorbar = fig.colorbar(ScalarMappable(norm=Normalize(0, 100), cmap=cmap), cax=cax)
    colorbar.set_label("Share within actual class (%)", rotation=270, labelpad=12,
                       fontsize=13)
    colorbar.ax.tick_params(labelsize=13)
    colorbar.outline.set_visible(False)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "rq1-confusion-matrices.png"
    fig.savefig(path, dpi=args.dpi, facecolor="white")
    plt.close(fig)
    print(f"Verified {len(matrices)} test matrices; {int(next(iter(matrices.values())).sum()):,} samples per model.")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
