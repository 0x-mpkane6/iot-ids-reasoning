"""Plot a validation-only threshold grid for RF-to-LLM routing.

Run from repository root: python scripts/reasoning/plot_routing_heatmap.py
This does not call an LLM or use test labels for threshold selection.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "iot-ids-matplotlib"))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

from audit_routing import CALL_BUDGET, OUT, ROOT, TAU, choose_theta, read_predictions


TAUS = (0.70, 0.80, 0.90, 0.95, 0.99, 1.00)
THETAS = (0.70, 0.80, 0.90, 0.95, 0.98, 0.99, 1.00)


def main() -> None:
    rows = list(read_predictions("validation").values())
    selected_theta, _ = choose_theta(rows, CALL_BUDGET)
    thetas = tuple(sorted(set((*THETAS, selected_theta))))
    baseline_alerts = sum(row["attack_score"] >= TAU for row in rows)
    total_errors = sum(row["actual"] != row["predicted"] for row in rows)
    calls = np.zeros((len(TAUS), len(thetas)), dtype=float)
    errors = np.zeros_like(calls)
    records = []
    for i, tau in enumerate(TAUS):
        for j, theta in enumerate(thetas):
            selected = [row for row in rows if row["attack_score"] >= tau
                        and row["max_prob"] < theta]
            call_count = len(selected)
            error_count = sum(row["actual"] != row["predicted"] for row in selected)
            calls[i, j] = 100 * call_count / baseline_alerts
            errors[i, j] = 100 * error_count / total_errors
            records.append({
                "split": "validation", "tau_alert": tau, "theta_max_rf_probability": theta,
                "calls": call_count, "calls_pct_of_original_tau_0_70": calls[i, j],
                "rf_errors_routed": error_count, "rf_errors_total": total_errors,
                "rf_error_capture_pct_of_all_errors": errors[i, j],
            })

    OUT.mkdir(parents=True, exist_ok=True)
    csv_path = OUT / "heatmap_validation_grid.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

    sns.set_theme(style="white", context="paper", font="DejaVu Sans")
    # A 9.4 in source scaled to a 16 cm report width keeps 14 pt labels
    # above 9 pt in the final document while fitting values within cells.
    plt.rcParams.update({"font.size": 14})
    fig, axes = plt.subplots(2, 1, figsize=(9.4, 8.2))
    fig.subplots_adjust(left=0.13, right=0.88, bottom=0.10, top=0.94, hspace=0.56)
    panels = (
        (axes[0], calls, "LLM calls / original alerts (%)",
         ["#f4f7f8", "#d7e8ea", "#91bdc1", "#438592", "#205568"], 12),
        (axes[1], errors, "RF errors routed / all RF errors (%)",
         ["#f5f8f3", "#dcebd5", "#97c69b", "#438f74", "#185d4e"], 100),
    )
    for ax, matrix, title, colors, upper in panels:
        cmap = LinearSegmentedColormap.from_list("threshold_map", colors)
        sns.heatmap(matrix, ax=ax, cmap=cmap, vmin=0, vmax=upper,
                    annot=True, fmt=".1f", linewidths=0.8, linecolor="white",
                    xticklabels=[f"{value:.3g}" for value in thetas],
                    yticklabels=[f"{value:.2f}" for value in TAUS],
                    cbar_kws={"shrink": 0.82, "pad": 0.02, "label": "Percent"},
                    annot_kws={"fontsize": 14, "fontweight": "medium"})
        ax.set_title(title, fontsize=16, weight="semibold", pad=10)
        ax.set_xlabel("θ · RF confidence", labelpad=7, fontsize=14)
        ax.set_ylabel("τ · anomaly cutoff", labelpad=7, fontsize=14)
        ax.tick_params(axis="both", length=0, labelsize=14)
        ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
        colorbar = ax.collections[0].colorbar
        colorbar.set_label("Percent", fontsize=14)
        colorbar.ax.tick_params(labelsize=14)
        for label, value in zip(ax.texts, matrix.flat):
            label.set_color("white" if value > 0.55 * upper else "#263b46")
        chosen_i = TAUS.index(TAU)
        chosen_j = thetas.index(selected_theta)
        ax.add_patch(Rectangle((chosen_j, chosen_i), 1, 1,
                               fill=False, edgecolor="#c95443", linewidth=3))
    figure_dir = ROOT / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    png_path = figure_dir / "rq4-validation-threshold-heatmap.png"
    fig.savefig(png_path, dpi=300, facecolor="white")
    plt.close(fig)
    selected = next(row for row in records if row["tau_alert"] == TAU
                    and row["theta_max_rf_probability"] == selected_theta)
    print(f"Wrote {csv_path} and {png_path}")
    print(f"Selected cell: {selected['calls']} calls, "
          f"{selected['rf_errors_routed']}/{total_errors} total RF errors routed")


if __name__ == "__main__":
    main()
