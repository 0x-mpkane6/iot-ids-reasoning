# ESP32 demo evidence

## Latest: lab RF v2 on harder ESP32 scenarios (2026-11-27 local time)

The default demo now uses **RF lab v2**. Two new held-out live captures:
**0/90 benign false alerts, 48/54 scan-flow alerts, 6/6 scan episodes detected**;
54/54 HTTP requests delivered. Compared on the same captures, v1 had six false
alerts and detected 22/54 scan flows. V2 adds multi-service HTTP and TCP health
checks as controls, plus open-port and slow scans. Both PCAP verifications PASS.

See [the complete final report at repository root](../../ESP32_RESULTS.md) and
[v2 evaluation](lab_evaluation_v2/README.md). The following v1 and baseline
sections are historical results on different experiments.

## Historical: separate lab RF v1 quality improvement

The earlier PowerShell demo used **ESP32 Lab RF v1 (Normal/PortScan)**.
On two new live capture sessions held out after model freeze: **0/102 benign
alerts**, **32/34 port-probe alerts**, with both scan episodes detected at the
second probe. This is a separate, narrowly scoped model trained with the same
lab extractor, not an improved five-class IoTID20 baseline.

See [full comparison, methodology and limitations](lab_evaluation_v1/README.md),
[machine-readable evaluation](lab_evaluation_v1/evaluation.json), and
[run instructions](../../firmware/esp32_gateway/README.md). The baseline and its
historical failures below remain unchanged. The model still makes some wrong
argmax labels below the alert threshold; the report distinguishes these from alerts.

## Live gateway integration: 2026-11-26

**ESP32 → real Wi-Fi TCP → PC capture → 79 measured features → existing RF →
persisted alert now runs end to end. Detection quality is not validated.**
The ESP32 actively originates traffic; USB only supplies power and commands.
Firmware is flashed on COM3. PC is both collection endpoint and IDS process,
not a forwarding router. See [run instructions](../../firmware/esp32_gateway/README.md)
and the [experimental feature contract](../../scripts/demo/flow_features.md).

Primary evidence: [gateway_20261126T093815Z](gateway_20261126T093815Z/).

| Scenario | Observed flow count | HTTP received | RF prediction | Alerts |
|---|---:|---:|---|---:|
| Normal telemetry, ~1 request/s | 12 | 12 | DoS for all | 12 false positives |
| Bounded burst, 50 ms pause | 12 | 12 | DoS for all | 12; not proof of DoS |
| Local port connection probes | 12 | Not applicable | DoS for all | 12; wrong attack class |

The run captured **228 packets, 36 flows, 36 RF alerts** at the unchanged
threshold `1-P(Normal) >= 0.70`. Normal false-positive fraction is **12/12**
in this small lab run; this is not an acceptable IDS accuracy result.
Mean single-flow RF inference was **21.93 ms**. Mean first-packet-to-alert
was **2092.07 ms**, including the explicit **2-second flow idle timeout**.
These are measured separately from HTTP latency and from batch test latency.

[verification.json](gateway_20261126T093815Z/verification.json) passes independent
PCAP/model hashes, every-frame-once accounting, directional payload/header
totals, feature-vector hashes, fresh RF probability reproduction and alert
threshold/provenance. Tests: **25 passed, 1 skipped** across the new feature
tests and existing reasoning tests. Capture log reports 228 packets; it does
not provide a packet-drop count, so no zero-drop claim is made.

[model_diagnosis.json](gateway_20261126T093815Z/model_diagnosis.json) shows every
tree starts with `Flow_Duration` split around 551. The 3,860 Normal test rows
range from 18 to 550 in that feature; measured normal TCP connections here
range from **11,961 to 25,323 microseconds**. This supports substantial
distribution/extraction mismatch. The unknown IoTID20 extractor contract
prevents attributing this solely to the device or model. No timing values,
labels, weights or thresholds were modified to make predictions look correct.

Baseline RF SHA-256 remains
`e7f31493831db123e8ae9e4c1f09b6ebc687c1bad5e81d7d5e01e47e7144d269`.
PCAP SHA-256 is
`282ac8ca4e87b1372f2b12522202714668c1ee1da6031e34ac0d2f2a120bbc05`.
Source hashes and dependency versions are in the run's `summary.json`.

No Docker or synthetic feature vectors were needed. No LLM calls, retraining,
firewall changes or mitigation were performed. To establish useful detection,
recover the original extractor contract or evaluate a separately named lab
model on independently captured sessions with a fixed extractor.

Development evidence: `gateway_hardware_smoke_v2/` is a smaller successful
12-flow hardware run; `gateway_hardware_smoke/` records an initial tshark
option error with no completed inference; `gateway_old_capture_validation/`
is re-extraction of the historical PCAP (206 packets/20 flows), not live data.

## Historical capture-only demo

The ESP32 provides a Wi-Fi AP and HTTP telemetry service; the PC captures its own traffic to the board. See [firmware and flashing instructions](../../firmware/esp32_demo/README.md). The AP credential in this firmware is a public demo password.

## Recorded run: 2026-11-21

[benign_20261121T120541Z](benign_20261121T120541Z/) contains:

- `traffic.pcapng`: original capture, viewable in Wireshark.
- `capture.log`: dumpcap output, 206 packets and zero drops.
- `packets.tsv`: packet timestamps, IPs, ports, TCP streams and HTTP fields.
- `requests.json`: individual HTTP results and device telemetry.
- `summary.json`: aggregate counts, latency and capture SHA-256.

All 20 sequential GET requests returned HTTP 200. The capture has 206 packets and 20 TCP streams. Mean HTTP latency was 19.8058 ms (not ML/IDS latency).

PCAP SHA-256: `7608d7220cf668cb179df1e8c2c2be80e403c5e32c9ead3c379a89f69b35806b`.

## Repeat on Windows

Install Python and Wireshark with its capture driver, connect to the ESP32 AP, and run from the repository root:

```powershell
& 'C:/Program Files/Wireshark/dumpcap.exe' -D
python scripts/demo/capture_benign.py --interface '<interface ID from dumpcap>'
```

The script creates a timestamped report directory, captures for 28 seconds and sends 20 sequential requests at a target rate of one per second.

## Extractor audit

`extractor_audit/` contains experimental flow CSV, feature-name mapping, dependency versions and audit results. Reproduce in a separate environment:

```powershell
python -m venv .venv-flow
./.venv-flow/Scripts/python.exe -m pip install -r reports/esp32/extractor_audit/requirements.lock.txt
./.venv-flow/Scripts/python.exe scripts/demo/audit_extractor.py
```

This overwrites the audit reports. CICFlowMeter 0.5.0 counted 226 packets versus 206 observed, with discrepancies in all 20 flows. The candidate is **rejected for baseline inference**; matching feature names does not establish compatible units or formulas. The script assertions reproduce this discrepancy, not acceptance of the extractor.

This capture demonstrates real HTTP traffic, not a completed live IDS. It does not demonstrate RF inference on ESP32 traffic, attack detection, false-positive rate, real LLM calls or mitigation.
