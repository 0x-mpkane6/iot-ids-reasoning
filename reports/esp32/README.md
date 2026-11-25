# ESP32 demo evidence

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
