# ESP32 Lab RF v1

Separate experimental RandomForest for **Normal versus PortScan**, trained on
real ESP32 TCP traffic captured at the Windows gateway. This does not replace
`models/RandomForest/RandomForest.joblib` and does not inherit IoTID20's five-class
accuracy. This small frozen lab artifact is included in the repository;
`training.json` records its SHA-256, hyperparameters, source hashes and splits.

Training: `reports/esp32/lab_train_01` (64 flows) and `lab_train_02` (72 flows).
Validation: `lab_validation_01` (48 flows). Entire capture sessions are separated;
there is no random row split. Model and threshold were fixed before collecting
the two held-out live sessions `lab_test_01` and `lab_test_02`.

The classifier uses eight features: five TCP packet/flag counts plus three causal
three-second connection-context counts. Endpoint port values, absolute timestamps,
flow duration, payload lengths, flow IDs and scenario names are excluded.
Gateway logs retain all 79 flow features plus the three context features for audit.

Ground truth is the controlled traffic scenario: normal telemetry, bounded burst,
and repeated attempts to a single unavailable service are **Normal**; attempts to
multiple ports are **PortScan**. This does not show actual DoS, Mirai, MITM, or
malware. All early scan misses are included in reported metrics.

Training configuration: 200 trees, max depth 4, min leaf 3, max_features=None,
balanced class weights, seed 42. Threshold remains 0.70. Validation observed 0/36
benign alerts and 11/12 scan-flow alerts; these are validation, not test results.

Reproduce into a **new** output directory:

```powershell
python scripts/demo/lab_rf.py train --train reports/esp32/lab_train_01 reports/esp32/lab_train_02 --validation reports/esp32/lab_validation_01 --out models/experiments/esp32_lab_rf_reproduced
```

Evaluate held-out captures into a new report directory:

```powershell
python scripts/demo/lab_rf.py evaluate --model models/experiments/esp32_lab_rf_v1/RandomForest.joblib --runs reports/esp32/lab_test_01 reports/esp32/lab_test_02 --out reports/esp32/lab_evaluation_reproduced
```

The gateway checks extractor source hashes before inference; training and evaluation
reject capture overlap. A changed feature contract requires a new model artifact.
This small lab has one device and one PC, no benign multi-service workload or slow
scan coverage. General deployment requires broader captures and independent testing.
