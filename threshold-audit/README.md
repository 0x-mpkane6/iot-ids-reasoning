# Threshold audit

`baseline.lock.json` is a snapshot of the **old** RF → LLM rule and the exact
artifacts used to measure it. It is not loaded by the live pipeline. Do not edit
it when trying a new threshold. `study_plan.json` records the **experimental**
budget and routing policy; the selection script reads it when choosing theta.
The plan is marked retrospective because the current test results were already
inspected before it was written. It must not be presented as preregistered.

## Reproduce steps 3–5

Run these commands **in order** from the repository root. They read saved RF
predictions and LLM outputs; none calls an API or retrains RF.

```powershell
python threshold-audit/verify_baseline.py
python scripts/reasoning/plot_routing_heatmap.py
python threshold-audit/select_threshold.py
python scripts/reasoning/audit_routing.py
python scripts/reasoning/plot_selected_policy_heatmap.py
python threshold-audit/check_routing_controls.py
```

Step 3 writes the validation-only grid and heatmap under
`reports/reasoning/routing_audit/`. Step 4 writes
`selected_threshold.json`, recording the validation-only decision and hashes
of its inputs. Step 5 requires that frozen selection and verifies it before
reading test predictions. The report-ready interpretation is in [results.md](results.md).
The heatmap command creates a class-level heatmap for the frozen policy on both
splits; it does not search for another threshold on test.
The final control script samples an equal number of alerts at random and lists
the RF errors omitted by the frozen policy. Its results are in
[`routing_controls.md`](../reports/reasoning/routing_audit/routing_controls.md).

The baseline check compares eight source files with their SHA-256 hashes. The RF
model bundle is ignored by Git, so it must be present locally for this check.

## What does “10% of calls” mean?

The old rule invokes the LLM once for every alert where `anomaly_score >= 0.70`.
It produced **42,344 alerts on validation** and **42,357 alerts on test**. A 10%
budget means at most `floor(0.10 × old_alert_count)` selected alerts: 4,234 on
validation and 4,235 on test. The denominator is **old alerts**, not all flows.

For an added RF confidence gate `max(P_RF(class)) < theta`:

```text
new_calls = count(anomaly_score >= 0.70 and max_rf_probability < theta)
offline_call_ratio = new_calls / old_alert_count
```

Offline `new_calls` counts selected **logical invocations**, not actual HTTP
requests or billed tokens. Retries may make those larger.

The 10% figure is an **illustrative evaluation budget**, not an existing
configuration value or a guarantee about future traffic. Choose a budget before
selecting `theta`, using validation only. For the 10% scenario, the current
[offline audit](../reports/reasoning/routing_audit/summary.md) selected
`theta = 0.99` from validation: 4,117/42,344 calls (9.72%). Holding that rule
fixed on test gives 4,202/42,357 calls (9.92%). The saved full-run outputs cover
these selected test alerts, so this retrospective check makes no new API calls.

An online confidence threshold alone cannot guarantee a 10% share on new
traffic. To **enforce** a cap during a live run, count alert events and actual
outbound API attempts in a defined time window or alert batch, stop sending
when its quota is reached, and record retries as additional attempts. Report
both `selected_alerts / old_rule_alerts` and `api_attempts / old_rule_alerts`.

`gamma_min = 0.60` applies **after** the LLM replies. It changes whether a
response is accepted, not whether an API call was made. Do not tune it to
maximize accepted responses without a human-reviewed quality label.
