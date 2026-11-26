"""Offline controls for the frozen RF-to-LLM policy; no API or training.

Run from the repository root: python threshold-audit/check_routing_controls.py
"""

from __future__ import annotations

import csv
import json
import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.reasoning.audit_routing import (
    CLASS_ORDER,
    OUT,
    TAU,
    load_frozen_selection,
    read_predictions,
)


SEED = 20261126
REPETITIONS = 2000


def empirical_quantile(sorted_values: list[int], fraction: float) -> int:
    return sorted_values[math.floor((len(sorted_values) - 1) * fraction)]


def main() -> None:
    validation = list(read_predictions("validation").values())
    theta, _ = load_frozen_selection(validation)
    test = list(read_predictions("test").values())
    alerts = [row for row in test if row["attack_score"] >= TAU]
    selected = [row for row in alerts if row["max_prob"] < theta]
    errors = [row for row in alerts if row["actual"] != row["predicted"]]
    skipped = [row for row in errors if row["max_prob"] >= theta]
    selected_error_count = sum(
        row["actual"] != row["predicted"] for row in selected
    )
    assert len(alerts) == 42357 and len(selected) == 4202
    assert len(errors) == 640 and selected_error_count == 616
    assert len(skipped) == 24

    # Uniform sampling without replacement from the SAME original alert pool,
    # at the SAME number of logical LLM calls as the frozen policy.
    error_indices = {
        index for index, row in enumerate(alerts)
        if row["actual"] != row["predicted"]
    }
    generator = random.Random(SEED)
    random_counts = [
        sum(index in error_indices for index in generator.sample(range(len(alerts)), len(selected)))
        for _ in range(REPETITIONS)
    ]
    random_counts.sort()
    population = len(alerts)
    errors_in_population = len(errors)
    sample_size = len(selected)
    expected = sample_size * errors_in_population / population
    variance = (sample_size * errors_in_population / population
                * (1 - errors_in_population / population)
                * (population - sample_size) / (population - 1))
    skipped_by_class = Counter(row["actual"] for row in skipped)

    result = {
        "source": "evaluation/RandomForest/test/predictions.csv",
        "selection": "frozen validation-selected theta; test was previously inspected",
        "tau_alert": TAU,
        "theta_strict_less_than": theta,
        "original_alerts": population,
        "eligible_rf_errors": errors_in_population,
        "calls_per_policy": sample_size,
        "frozen_policy_errors_routed": selected_error_count,
        "frozen_policy_errors_skipped": len(skipped),
        "skipped_with_rf_max_probability_one": sum(
            row["max_prob"] == 1.0 for row in skipped
        ),
        "random_control": {
            "method": "uniform sample without replacement from original test alerts",
            "seed": SEED,
            "repetitions": REPETITIONS,
            "expected_errors": expected,
            "theoretical_sd": math.sqrt(variance),
            "simulated_mean": statistics.fmean(random_counts),
            "simulated_sd": statistics.pstdev(random_counts),
            "simulated_min": random_counts[0],
            "simulated_p2_5": empirical_quantile(random_counts, 0.025),
            "simulated_median": statistics.median(random_counts),
            "simulated_p97_5": empirical_quantile(random_counts, 0.975),
            "simulated_max": random_counts[-1],
            "replicates_at_least_frozen_policy": sum(
                count >= selected_error_count for count in random_counts
            ),
        },
        "skipped_eligible_rf_errors_by_true_class": {
            label: skipped_by_class[label] for label in CLASS_ORDER
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "routing_controls.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (OUT / "skipped_rf_errors.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["row_id", "true_class", "rf_prediction", "anomaly_score",
                         "rf_max_probability"])
        for row in sorted(skipped, key=lambda item: item["row_id"]):
            writer.writerow([row["row_id"], row["actual"], row["predicted"],
                             row["attack_score"], row["max_prob"]])

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
