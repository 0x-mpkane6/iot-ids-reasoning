# Offline controls for the frozen routing policy

Reproduce from the repository root with
`python threshold-audit/check_routing_controls.py`. The script reads the saved
RandomForest validation and test predictions, verifies the validation-selected
threshold against `selected_threshold.json`, and makes no LLM API request.
Machine-readable results are in [routing_controls.json](routing_controls.json);
the 24 omitted eligible errors are listed by `row_id` in
[skipped_rf_errors.csv](skipped_rf_errors.csv).

## Equal-call random control

The population is the **42,357 original test alerts** (`s(x) >= 0.70`), including
**640 RF classification errors**. The frozen `theta = 0.99` policy selects
**4,202 alerts** and routes **616/640 errors**. For each of 2,000 random trials,
the control selects **exactly 4,202** original alerts uniformly **without
replacement**. The pseudorandom seed is `20261126`. Neither the call count nor
the threshold is chosen from test performance.

| Policy on the original test alerts | Calls | RF errors routed | Share of 640 eligible errors |
|---|---:|---:|---:|
| Frozen RF-confidence gate | 4,202 | 616 | 96.25% |
| Uniform random, 2,000 trials | 4,202 | mean 63.48; 2.5th–97.5th percentiles 49–79 | mean 9.92% |

The exact random expectation is `4,202 × 640 / 42,357 = 63.49` errors, with
hypergeometric standard deviation `7.51`. The simulated mean is `63.48`,
standard deviation `7.56`, and range `34–92`. None of the 2,000 random trials
reached 616. The percentile interval describes the **random policy's trial
distribution**, not uncertainty about the frozen policy or generalization to
another dataset. This control demonstrates enrichment for RF errors at the
same logical call count; it does not measure LLM correction accuracy.

## Errors the new gate omits

The original alert rule routes 640 of the 669 total test RF errors. Of those
640 eligible errors, the new confidence gate omits **24**:

| True class | Eligible RF errors in old alerts | Routed by new gate | Omitted |
|---|---:|---:|---:|
| Normal | 40 | 37 | 3 |
| DoS | 5 | 5 | 0 |
| Mirai | 147 | 142 | 5 |
| Scan | 279 | 264 | 15 |
| MITM ARP Spoofing | 169 | 168 | 1 |
| **Total** | **640** | **616** | **24** |

Fourteen of the 24 omitted errors have RF maximum class probability **exactly
1.0**. The new gate cannot select them with strict `max_probability < 0.99`;
raising `theta` to 1.0 would still omit them. This illustrates why the RF score
must not be interpreted as calibrated correctness. Another **29 RF errors**
were already outside the original anomaly-score alerts; the confidence gate
cannot recover those either.

The call count by true class also changes substantially: **DoS 5,939 → 13**,
Mirai 28,129 → 2,366, Scan 5,670 → 934, and MITM ARP Spoofing 2,579 → 852.
All five eligible DoS RF errors remain routed, but most DoS alerts lose the
additional LLM explanation. This is a material cost of the policy even when
the overall error-routing rate remains high.

## Interpretation

This is a retrospective exploratory replay. Test data had been inspected
before the routing study, so these figures are not a fresh independent
held-out confirmation. The random control is a deliberately simple baseline;
it shows that the policy selects RF-error cases more often than an uninformative
choice at the same budget. It does **not** establish superiority over other
targeted routing policies, improvements in IDS accuracy or reasoning quality,
lower actual API billing, or a hard 10% live-traffic cap.
