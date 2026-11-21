"""Select and record the RF-to-LLM confidence threshold using validation only."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/reasoning"))

from audit_routing import CALL_BUDGET, TAU, choose_theta, read_predictions, routing_stats  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    validation = list(read_predictions("validation").values())
    theta, max_calls = choose_theta(validation, CALL_BUDGET)
    stats = routing_stats(validation, theta)
    baseline_alerts = sum(row["attack_score"] >= TAU for row in validation)
    assert stats["calls"] <= max_calls
    selection = {
        "selection_split": "validation",
        "tau_alert": TAU,
        "budget_fraction_of_baseline_alerts": CALL_BUDGET,
        "baseline_alerts": baseline_alerts,
        "max_validation_calls": max_calls,
        "routing_rule": "anomaly_score >= tau_alert and max_rf_probability < theta",
        "selected_theta": theta,
        "validation_result": stats,
        "source_sha256": {
            "evaluation/RandomForest/validation/predictions.csv": sha256(
                ROOT / "evaluation/RandomForest/validation/predictions.csv"
            ),
            "threshold-audit/study_plan.json": sha256(ROOT / "threshold-audit/study_plan.json"),
            "threshold-audit/baseline.lock.json": sha256(ROOT / "threshold-audit/baseline.lock.json"),
        },
    }
    output = ROOT / "threshold-audit/selected_threshold.json"
    output.write_text(json.dumps(selection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Selected theta={theta:.6g} using validation only")
    print(f"Calls={stats['calls']}/{baseline_alerts} ({stats['pct_of_original_calls']:.2f}%); "
          f"RF errors routed={stats['rf_errors_routed']}/{stats['rf_errors_in_original_alerts']}")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
