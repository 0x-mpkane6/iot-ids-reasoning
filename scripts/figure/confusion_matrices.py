"""Plot the six saved test confusion matrices; no training/evaluation required."""
import argparse
import json
import os
from pathlib import Path
import tempfile

# Keep font-cache writes inside a writable temporary directory; no display needed.
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "iot-ids-matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODELS = {
    "RandomForest": "Random Forest (RF)", "DecisionTree": "Decision Tree (DT)",
    "KNN": "K-Nearest Neighbors (KNN)", "CNN": "CNN", "LSTM": "LSTM",
    "CNN_LSTM": "CNN-LSTM",
}


def load_matrices(evaluation_dir, labels):
    matrices, sample_counts, dataset_hashes = {}, None, set()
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
        if (matrix.sum(axis=1) == 0).any():
            raise ValueError(f"A test class has no samples: {model}")
        counts = matrix.sum(axis=1)
        if sample_counts is not None and not np.array_equal(counts, sample_counts):
            raise ValueError(f"Test class counts differ between models: {model}")
        sample_counts = counts
        metrics = json.loads((folder / "metrics.json").read_text())
        if metrics["split"] != "test" or metrics["rows"] != int(matrix.sum()):
            raise ValueError(f"Test metadata does not match counts: {model}")
        if not np.isclose(np.trace(matrix) / matrix.sum(), metrics["summary"]["accuracy"]):
            raise ValueError(f"Matrix accuracy does not match metrics: {model}")
        if metrics.get("evaluation_csv_sha256"):
            dataset_hashes.add(metrics["evaluation_csv_sha256"])
        matrices[model] = matrix
    if len(dataset_hashes) > 1:
        raise ValueError("Models were evaluated on different test CSV files")
    return matrices


def draw_matrix(ax, matrix, labels, title, normalization, compact=False):
    values = matrix
    image = ax.imshow(values, cmap="Blues", norm=normalization, interpolation="nearest")
    ticks = [label.replace("MITM ARP Spoofing", "MITM ARP\nSpoofing") for label in labels]
    ax.set_xticks(range(len(labels)), ticks, rotation=30, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(labels)), ticks)
    ax.set_xlabel("Predicted class")
    ax.set_ylabel("Actual class")
    ax.set_title(title, pad=12, fontweight="bold")
    ax.tick_params(axis="both", length=0, labelsize=9 if compact else 10)
    ax.set_xticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=0.8)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for row in range(len(labels)):
        for column in range(len(labels)):
            value = values[row, column]
            text = f"{int(value):,}"
            ax.text(column, row, text, ha="center", va="center",
                    color="white" if normalization(value) > 0.5 else "#172b4d",
                    fontsize=9 if compact else 11)
    return image


def save_figure(fig, path, dpi):
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, default=ROOT / "evaluation")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "figures")
    parser.add_argument("--data-config", type=Path, default=ROOT / "configs/iotid20.json")
    parser.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    if args.dpi <= 0:
        parser.error("dpi must be positive")
    labels = json.loads(args.data_config.read_text())["classes"]
    matrices = load_matrices(args.evaluation_dir, labels)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    written = []
    normalization = Normalize(vmin=0, vmax=max(m.max() for m in matrices.values()))
    for model, matrix in matrices.items():
        fig, ax = plt.subplots(figsize=(7.6, 6.5), layout="constrained")
        image = draw_matrix(ax, matrix, labels, f"{MODELS[model]} — Test set", normalization)
        fig.colorbar(image, ax=ax, shrink=0.85, pad=0.03, label="Number of flows")
        path = args.output_dir / f"{model}_confusion_matrix_test_counts.png"
        save_figure(fig, path, args.dpi)
        written.append(str(path))
    fig, axes = plt.subplots(2, 3, figsize=(18, 13.8), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.12, w_pad=0.08, hspace=0.12, wspace=0.04)
    for ax, (model, matrix) in zip(axes.flat, matrices.items()):
        image = draw_matrix(ax, matrix, labels, MODELS[model], normalization, compact=True)
    fig.suptitle("IoTID20 — Test confusion matrices (counts)", fontsize=18, fontweight="bold")
    fig.colorbar(image, ax=axes.ravel().tolist(), shrink=0.8, pad=0.02, label="Number of flows")
    path = args.output_dir / "all_models_confusion_matrix_test_counts.png"
    save_figure(fig, path, args.dpi)
    written.append(str(path))
    print(f"Verified {len(matrices)} test matrices, {int(next(iter(matrices.values())).sum()):,} samples per model.")
    print(f"Saved {len(written)} files to {args.output_dir}")


if __name__ == "__main__":
    main()
