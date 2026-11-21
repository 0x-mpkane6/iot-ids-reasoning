"""Plot a validation-only threshold grid for RF-to-LLM routing.

Run from repository root: python scripts/reasoning/plot_routing_heatmap.py
This does not call an LLM or use test labels for threshold selection.
"""

from __future__ import annotations

import csv

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from audit_routing import CALL_BUDGET, OUT, TAU, choose_theta, read_predictions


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

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.7), constrained_layout=True)
    panels = (
        (axes[0], calls, "LLM calls / original alerts (%)", "Blues", 0, 15),
        (axes[1], errors, "RF errors routed / all RF errors (%)", "Greens", 0, 100),
    )
    for ax, matrix, title, color, lower, upper in panels:
        image = ax.imshow(matrix, cmap=color, vmin=lower, vmax=upper, aspect="auto")
        ax.set_title(title, fontsize=12, weight="bold")
        ax.set_xlabel("theta: RF confidence cutoff")
        ax.set_ylabel("tau_alert: anomaly cutoff")
        ax.set_xticks(range(len(thetas)), [f"{value:.3g}" for value in thetas])
        ax.set_yticks(range(len(TAUS)), [f"{value:.2f}" for value in TAUS])
        for i in range(len(TAUS)):
            for j in range(len(thetas)):
                value = matrix[i, j]
                label = f"{value:.1f}"
                text_color = "white" if value > (lower + upper) / 2 else "black"
                ax.text(j, i, label, ha="center", va="center", fontsize=8,
                        color=text_color, weight="semibold")
        chosen_i = TAUS.index(TAU)
        chosen_j = thetas.index(selected_theta)
        ax.add_patch(Rectangle((chosen_j - 0.5, chosen_i - 0.5), 1, 1,
                               fill=False, edgecolor="#D33A2C", linewidth=2.5))
        fig.colorbar(image, ax=ax, shrink=0.85)
    fig.suptitle("RF-to-LLM threshold sweep | IoTID20 validation only\n"
                 f"Red boxes: tau={TAU:.2f}, theta={selected_theta:.3g} "
                 f"({CALL_BUDGET:.0%} call budget)",
                 fontsize=16, weight="bold")
    png_path = OUT / "heatmap_validation.png"
    fig.savefig(png_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    selected = next(row for row in records if row["tau_alert"] == TAU
                    and row["theta_max_rf_probability"] == selected_theta)
    print(f"Wrote {csv_path} and {png_path}")
    print(f"Selected cell: {selected['calls']} calls, "
          f"{selected['rf_errors_routed']}/{total_errors} total RF errors routed")


if __name__ == "__main__":
    main()
