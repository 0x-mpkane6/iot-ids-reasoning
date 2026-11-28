# iot-ids-reasoning
Reproduction and extension of Think Fast: Real-Time IoT Intrusion Reasoning Using IDS and LLMs at the Edge Gateway.

Reasoning pipeline: [reasoning/README.md](reasoning/README.md). Imported live and full-run results: [reports/README.md](reports/README.md#kết-quả-reasoning-layer-từ-full-run).

ESP32 live integration: [run the gateway demo](firmware/esp32_gateway/README.md),
[measured results and model limitations](reports/esp32/README.md). Real Wi-Fi
traffic now reaches RF and produces alerts. The default demo uses a separate
Normal/PortScan lab RF v2; [held-out live results](ESP32_RESULTS.md)
show reduced false alerts. The IoTID20 baseline remains unchanged.

Optional Gemini alert explanations: put your Gemini key in the git-ignored
`API_key.md` (or set `GEMINI_API_KEY`), install `requirements-reasoning.txt`
alongside `scripts/demo/requirements-gateway.txt`, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\CHAY_DEMO_LLM.ps1 -Count 8
```

Keep Internet available via Ethernet/USB tethering while Wi-Fi connects to ESP32.
The launcher makes one synthetic API connectivity check, then allows at most six
background explanations of RF alerts using `gemini-3.5-flash-lite`. Project API
quotas apply. Results are saved as `llm_results.jsonl`; advice is not executed.
See [video demo commands](LENH_QUAY_VIDEO_DEMO.md).
API connectivity and reanalysis of a saved ESP32 alert have been verified;
a fresh complete ESP32 + Gemini live run has not yet been verified.

Latest real ESP32 test: **0/90 benign false alerts, 48/54 scan-flow alerts,
6/6 scan episodes detected**, with 54/54 HTTP requests delivered.
