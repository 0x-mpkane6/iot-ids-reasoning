# Offline RF → LLM routing threshold audit

## Research question and method

Can an RF confidence gate reduce logical LLM invocations while still routing
most of the RF classification errors that were eligible under the original
alert rule? The original gate is `anomaly_score >= tau_alert`, with
`tau_alert = 0.70`; `gamma_min = 0.60` is applied only after an LLM response.
For this audit, both original thresholds are fixed. An eligible alert is sent
to the LLM only when `max(P_RF(class)) < theta`.

The budget was set to at most **10% of original alert invocations on
validation**, not 10% of all flows. The threshold was selected from RF
validation predictions only, then replayed without change on test. Saved
responses from both full LLM runs were joined by `row_id`; no new API request
was made. The source files were checked against the eight SHA-256 hashes in
[`baseline.lock.json`](baseline.lock.json).

## Step 3: validation threshold sweep

The [grid](../reports/reasoning/routing_audit/heatmap_validation_grid.csv) and
[heatmap](../figures/rq4-validation-threshold-heatmap.png) contain 42
`tau_alert × theta` combinations, all computed on validation. The left panel
shows selected alerts divided by the **42,344 original validation alerts**.
The right panel shows RF errors routed divided by **all 719 RF errors** in
validation. Its denominator therefore differs from the `691` RF errors in
original alerts. The original rule itself routes 691/719 RF errors and makes
42,344 logical LLM invocations.

Raising `tau_alert` alone saves few calls while dropping many attack alerts;
the new policy therefore keeps `tau_alert = 0.70`. The red heatmap cell is the
chosen 10% scenario, not an independently optimized result on test.

## Step 4: threshold selected on validation

The maximum allowed validation count is `floor(0.10 × 42,344) = 4,234`.
The selection rule chooses the largest observed RF confidence threshold whose
strict `< theta` gate stays within that count. The frozen
[`selected_threshold.json`](selected_threshold.json) records **theta = 0.99**:

| Validation metric | Original gate | Confidence gate |
|---|---:|---:|
| Logical LLM invocations | 42,344 | 4,117 (9.72% of original) |
| RF errors routed from original alerts | 691 | 671/691 (97.11%) |
| RF errors in original alerts skipped by new gate | 0 | 20 |

The selected threshold is a **routing cutoff on this RF model's scores**.
Its probabilities were not calibrated, so `0.99` must not be interpreted as
an observed 99% chance of correctness.

## Step 5: fixed-threshold replay on test

The test split contains 46,194 flows. The original rule triggered 42,357
alerts. Applying the frozen threshold yields:

| Test metric | Original gate | Confidence gate |
|---|---:|---:|
| Logical LLM invocations | 42,357 | 4,202 (9.92% of original) |
| Invocations avoided | 0 | 38,155 (90.08%) |
| RF errors routed from original alerts | 640/640 | 616/640 (96.25%) |
| RF errors in original alerts skipped by new gate | 0 | 24 |
| RF errors routed out of all 669 test RF errors | 640/669 | 616/669 |

Of the 24 eligible RF errors skipped, 3 are Normal, 0 DoS, 5 Mirai, 15 Scan,
and 1 MITM ARP Spoofing. The original alert gate already omitted 29 of the
669 test RF errors; the new gate does not recover them. **Routing an RF error
to an LLM is an opportunity for review, not a corrected prediction.**
The [equal-call random control and omitted-error audit](../reports/reasoning/routing_audit/routing_controls.md)
are reproducible without API calls. At 4,202 selected alerts, 2,000 uniform
random trials retained a mean of 63.48 of the 640 eligible RF errors
(2.5th–97.5th percentiles: 49–79), versus 616 for the confidence gate.
Fourteen of its 24 omitted errors have RF maximum probability exactly 1.0.

| True class | Original alerts | New LLM invocations | Share retained |
|---|---:|---:|---:|
| Normal | 40 | 37 | 92.50% |
| DoS | 5,939 | 13 | 0.22% |
| Mirai | 28,129 | 2,366 | 8.41% |
| Scan | 5,670 | 934 | 16.47% |
| MITM ARP Spoofing | 2,579 | 852 | 33.04% |

The large loss of DoS explanations is a material tradeoff. RF can still label
the skipped flows, but the saved LLM explanation is no longer invoked for them.
Class-level coverage should be reported alongside the total call reduction.
The [selected-policy heatmap](../reports/reasoning/routing_audit/heatmap_selected_policy_by_class.png)
shows call retention and eligible RF-error routing for every class on validation
and test. Its [CSV](../reports/reasoning/routing_audit/heatmap_selected_policy_by_class.csv)
contains the exact counts behind each cell. The test column evaluates the
already frozen threshold; it was not used to choose a new one.

The two existing LLM runs contain a response for every selected test alert:

| Saved response metric on 4,202 selected alerts | DeepInfra | MiniMax |
|---|---:|---:|
| Accepted at original `gamma_min = 0.60` | 4,140 (98.52%) | 4,202 (100%) |
| Median recorded pipeline latency | 1.90 s | 5.01 s |
| P90 recorded pipeline latency | 2.52 s | 12.67 s |
| At or below 1.5 s | 277 | 0 |

`Accepted` checks the LLM's reported confidence, not label correctness or
reasoning quality. The response subset was selected by RF confidence, so its
acceptance rate cannot be compared causally with the full-run rate. These
latencies are recorded values for the selected old requests; reducing request
volume in a new deployment may change queueing and latency.

## Interpretation and limits

This is a **retrospective, exploratory offline replay**. The test results had
been inspected before the study plan was written, so this is not a fresh,
untouched held-out evaluation of the research hypothesis. The result supports
the narrower claim that this deterministic gate would have selected only
4,202 of the 42,357 previously triggered test alerts while retaining 616 of
the 640 RF errors eligible for LLM review. It does not establish improved IDS
accuracy, better LLM reasoning, 90.08% lower billing, or a live 10% call cap.

The test split is attack-heavy; its call ratio need not carry over to live
IoT traffic. The RF scores are concentrated at 1.0, and a strict `< theta`
gate excludes those flows even at `theta = 1.0`. Online enforcement would
need to measure actual API attempts, including retries, over a defined time
window. The detailed [summary](../reports/reasoning/routing_audit/summary.md)
and machine-readable [metrics](../reports/reasoning/routing_audit/metrics.json)
contain the full class, threshold, LLM response, and latency breakdowns.
