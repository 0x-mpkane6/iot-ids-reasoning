# iot-ids-reasoning
Reproduction and extension of Think Fast: Real-Time IoT Intrusion Reasoning Using IDS and LLMs at the Edge Gateway.

Reasoning pipeline: [reasoning/README.md](reasoning/README.md). Imported live and full-run results: [reports/README.md](reports/README.md#kết-quả-reasoning-layer-từ-full-run).

ESP32 live integration: [run the gateway demo](firmware/esp32_gateway/README.md),
[measured results and model limitations](reports/esp32/README.md). Real Wi-Fi
traffic now reaches RF and produces alerts. The default demo uses a separate
Normal/PortScan lab RF v2; [held-out live results](ESP32_RESULTS.md)
show reduced false alerts. The IoTID20 baseline remains unchanged.

Latest real ESP32 test: **0/90 benign false alerts, 48/54 scan-flow alerts,
6/6 scan episodes detected**, with 54/54 HTTP requests delivered.
