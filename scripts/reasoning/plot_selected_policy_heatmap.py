"""Plot class-level effects of the frozen RF-to-LLM routing threshold."""

from __future__ import annotations

import csv

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from audit_routing import CLASS_ORDER, OUT, TAU, load_frozen_selection, read_predictions


def main() -> None:
    validation = list(read_predictions("validation").values())
    theta, _ = load_frozen_selection(validation)
    splits = {
        "validation": validation,
        "test": list(read_predictions("test").values()),
    }
    records = []
    call_rates = np.zeros((len(CLASS_ORDER), len(splits)))
    error_rates = np.zeros_like(call_rates)

    for column, (split, rows) in enumerate(splits.items()):
        for index, true_class in enumerate(CLASS_ORDER):
            old = [row for row in rows if row["actual"] == true_class
                   and row["attack_score"] >= TAU]
            new = [row for row in old if row["max_prob"] < theta]
            old_errors = [row for row in old if row["actual"] != row["predicted"]]
            new_errors = [row for row in new if row["actual"] != row["predicted"]]
            call_pct = 100 * len(new) / len(old) if old else float("nan")
            error_pct = 100 * len(new_errors) / len(old_errors) if old_errors else float("nan")
            call_rates[index, column] = call_pct
            error_rates[index, column] = error_pct
            records.append({
                "split": split,
                "true_class": true_class,
                "tau_alert": TAU,
                "theta_max_rf_probability": theta,
                "original_alerts": len(old),
                "selected_llm_invocations": len(new),
                "selected_pct_of_original_alerts": call_pct,
                "rf_errors_in_original_alerts": len(old_errors),
                "rf_errors_routed": len(new_errors),
                "rf_error_routing_pct": error_pct,
            })

    OUT.mkdir(parents=True, exist_ok=True)
    csv_path = OUT / "heatmap_selected_policy_by_class.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.6), constrained_layout=True)
    panels = (
        (axes[0], call_rates, "Alerts still sent to LLM (%)", "Blues",
         "selected_llm_invocations", "original_alerts"),
        (axes[1], error_rates, "Eligible RF errors still routed (%)", "Greens",
         "rf_errors_routed", "rf_errors_in_original_alerts"),
    )
    for axis, matrix, title, palette, numerator, denominator in panels:
        image = axis.imshow(matrix, cmap=palette, vmin=0, vmax=100, aspect="auto")
        axis.set_title(title, fontsize=12, weight="bold")
        axis.set_xticks(range(len(splits)), ["Validation", "Test"])
        axis.set_yticks(range(len(CLASS_ORDER)), CLASS_ORDER)
        for row_index, true_class in enumerate(CLASS_ORDER):
            for column, split in enumerate(splits):
                record = next(item for item in records if item["split"] == split
                              and item["true_class"] == true_class)
                value = matrix[row_index, column]
                label = (f"{value:.1f}%\n"
                         f"{record[numerator]:,}/{record[denominator]:,}")
                axis.text(column, row_index, label, ha="center", va="center",
                          fontsize=9, color="white" if value >= 55 else "black")
        fig.colorbar(image, ax=axis, shrink=0.85, label="Percent")
    fig.suptitle(f"Frozen RF-to-LLM policy: tau={TAU:.2f}, theta={theta:.2f}\n"
                 "Each cell shows retained share and selected/original counts",
                 fontsize=14, weight="bold")
    png_path = OUT / "heatmap_selected_policy_by_class.png"
    fig.savefig(png_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {csv_path} and {png_path}")


if __name__ == "__main__":
    main()
