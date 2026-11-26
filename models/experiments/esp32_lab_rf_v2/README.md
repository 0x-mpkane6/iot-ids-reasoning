# ESP32 Lab RF v2

Frozen binary **Normal / PortScan** RandomForest for the ESP32 Wi-Fi demo.
The small `RandomForest.joblib` artifact is included; `training.json` records
its SHA-256, dependency versions, source contract and capture split manifests.
The original five-class IoTID20 baseline is unchanged.

Training uses `v2_train_02` (36 flows) and `v2_train_03` (48 flows).
Validation uses `v2_validation_01` (56 flows). The diagnostic `v2_train_01`
is excluded because its earlier flow lifecycle fragmented TCP streams.
No random flow split is used. Validation: 0/35 benign alerts and 18/21 scan
alerts, including the first probe of each episode as a miss.

The ten classifier inputs describe TCP packet counts, application-bearing
packets, and causal connection outcomes in a ten-second window. No scenario,
absolute timestamp, endpoint port value, payload content/length or flow duration
is a classifier input. All 87 measured features are saved for audit.
See [feature and lifecycle contract](../../../scripts/demo/flow_features_v2.md).

The 200-tree, depth-5 RF and alert threshold 0.70 were frozen before collecting
`v2_test_01` and `v2_test_02`. These test captures are never fed back into training.
See [held-out evaluation](../../../reports/esp32/lab_evaluation_v2/README.md).

Reproduce into a new directory:

```powershell
python -m pip install -r scripts/demo/requirements-gateway.txt
python scripts/demo/lab_rf_v2.py train --train reports/esp32/v2_train_02 reports/esp32/v2_train_03 --validation reports/esp32/v2_validation_01 --out models/experiments/esp32_lab_rf_v2_reproduced
python scripts/demo/lab_rf_v2.py evaluate --model models/experiments/esp32_lab_rf_v2/RandomForest.joblib --runs reports/esp32/v2_test_01 reports/esp32/v2_test_02 --out reports/esp32/lab_evaluation_v2_reproduced
```

Git preserves exact source/capture bytes because these are hashed. The gateway
rejects changed source contracts or a changed alert threshold. Retraining with
a different environment may produce a different serialized binary.

This is a controlled, single-device lab model. Eight scenarios run separately,
with 11 seconds between phases; concurrent mixed traffic is not evaluated.
Port-only health checks across multiple services may resemble open-port scans.
Scans slower than the tested intervals, new devices, DoS, Mirai and MITM remain
unvalidated. An argmax attack label below 0.70 does not generate an alert.
