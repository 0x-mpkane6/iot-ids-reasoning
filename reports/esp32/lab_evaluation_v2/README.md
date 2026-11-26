# ESP32 lab v2 — held-out live evaluation

Two new captures after model freeze contain 792 packets and 144 flows, with
54/54 HTTP requests delivered. V2 produced **0/90 benign false alerts** and
**48/54 scan-flow alerts**, detecting all six scan episodes at the second probe.
Alert precision: 100%; recall: 88.89%; F1: 94.12% at threshold 0.70.

V1 scored offline on the same captures produced 6/90 false alerts and 22/54
scan-flow alerts. V2 was the model used for live inference; v1 latency is not
claimed. The six early-probe misses are included. Raw argmax v2 confusion is
`[[88,2],[2,52]]`; thresholded alert confusion is `[[90,0],[6,48]]`.

- [Full Vietnamese report at repository root](../../../ESP32_RESULTS.md):
  hardware, changes, per-scenario results, latency, commands and limitations.
- [evaluation.json](evaluation.json): aggregate metrics and split manifests.
- [predictions.jsonl](predictions.jsonl): paired v1/v2 scores for every flow.
- [test 1 verification](../v2_test_01/verification.json),
  [test 2 verification](../v2_test_02/verification.json): both PASS.
- [model and reproduction](../../../models/experiments/esp32_lab_rf_v2/README.md).

These are controlled single-device Normal/PortScan scenarios, separated by
11 seconds. Results do not establish mixed-workload or real-network performance,
IoTID20 extractor equivalence, or detection of DoS/Mirai/MITM.
