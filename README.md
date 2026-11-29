# iot-ids-reasoning

Reproduction and extension of *Think Fast: Real-Time IoT Intrusion Reasoning Using IDS
and LLMs at the Edge Gateway*. Two tiers: an ML detector that scores every flow, and an
LLM tier that explains only the alerts a routing gate lets through.

## Layout

| Path | Contents |
|---|---|
| `dataset/` | IoTID20 reduced to 79 features, frozen train/validation/test indices, split report; the raw CSV is fetched separately |
| `configs/` | One JSON per model, plus `baselines.lock.json` pinning the six frozen baselines |
| `scripts/` | Data preparation, per-model train/evaluate entry points, audits, reasoning CLIs, figure and gateway scripts |
| `models/` | `training.json` provenance per model; the two ESP32 lab RF bundles are committed, baseline weights stay local and are gitignored |
| `evaluation/` | Per-model validation/test metrics, per-class reports, confusion matrices, curves, predictions |
| `threshold-audit/` | Routing study: plan, baseline snapshot, theta selection, control checks |
| `reasoning/` | Detector wrapper, prompt builder, LLM client, pipeline, mitigation, telemetry |
| `reports/` | Reasoning runs, routing audit, ESP32 captures and model audits |
| `firmware/` | ESP32 gateway and demo sketches |
| `figures/` | Figures generated for the report |
| `tests/` | pytest suite: frozen baselines, config lock, inference, lab models, reasoning |

## Three parts of the study

### 1. Offline baselines

Six models (DT, RF, KNN, CNN, LSTM, CNN-LSTM) are trained on the same 79-feature splits and
scored on 46 194 held-out flows. RF leads with 98.55% accuracy and 97.57% macro-F1 and trains
in ~194 s, against 1 018-1 368 s for the deep models. All six are frozen in
`configs/baselines.lock.json`: `train_baselines.py` reuses a frozen model when its artifact is
present, and `scripts/audit_baselines.py` re-verifies configs, checksums, splits and reloaded
inference.

The same tier feeds the LLM study: an alert is an anomaly score `1 - P(Normal) >= 0.70`, which
gives 42 357 test alerts for the LLM tier to explain.

### 2. Threshold and routing audit

Sending every alert to an LLM is the cost problem the report measures. A second gate forwards
an alert only when the RF probabilities are flat, `max(P_RF(class)) < theta`. Theta is selected
on validation alone (4 117 of 42 344 alerts, 9.72%), then held fixed on test (4 202 of 42 357,
9.92%). On test the gate keeps 616 of 640 RF errors, while an equal-size random sample keeps
about 63 of 640. The study is retrospective and is labelled as such, not preregistered.

### 3. ESP32 testbed

The live tier runs on an ESP32 soft-AP with a host gateway, using a separate 10-feature
Normal/PortScan model (`models/experiments/esp32_lab_rf_v2`) because lab traces do not carry the
IoTID20 extractor fields. On the recorded runs: 0 of 90 benign flows alerted, 48 of 54 scan
flows alerted, 6 of 6 scan episodes detected, 54 of 54 HTTP requests delivered. LLM output on
testbed alerts is explanation only; suggested actions are never executed.

## Reproduce

```powershell
python -m pip install -r requirements.txt
python scripts/train_baselines.py            # trains the baselines, reusing frozen ones when present
python scripts/figure/confusion_matrices.py  # figures/rq1-confusion-matrices.png
python threshold-audit/verify_baseline.py
python scripts/reasoning/plot_routing_heatmap.py   # validation-only grid
python threshold-audit/select_threshold.py         # freezes theta
```

`scripts/prepare_iotid20.py` regenerates the splits and needs the raw CSV at the path set in
`configs/iotid20.json`. Baseline weights are not committed, so a fresh clone can rebuild the
figures and tables from the committed `evaluation/` artifacts without retraining, and needs a
training run only to score new data. The routing scripts read saved RF predictions and saved LLM
outputs; none of them retrains a model or calls an API.

## Reading the numbers

- Timings are batch totals divided by row count, not single-flow latency.
- The RF scores are uncalibrated; the routing gate exploits their concentration near 1.0, not
  their probability meaning.
- Offline and testbed results come from different models and different data, so their F1 values
  are not comparable side by side.

## Live demo

Put a Gemini key in the git-ignored `API_key.md` (or set `GEMINI_API_KEY`), install
`requirements-reasoning.txt` and `scripts/demo/requirements-gateway.txt`, then:

```powershell
powershell -ExecutionPolicy Bypass -File .\CHAY_DEMO_LLM.ps1 -Count 8
```

This makes one connectivity check and at most six background explanations using
`gemini-3.5-flash-lite`; results land in `llm_results.jsonl`. Keep Internet on Ethernet/USB
tethering while Wi-Fi is attached to the ESP32. Video-day commands are in
[LENH_QUAY_VIDEO_DEMO.md](LENH_QUAY_VIDEO_DEMO.md).

## Further reading

- [reasoning/README.md](reasoning/README.md) - pipeline, prompts, providers
- [reports/README.md](reports/README.md) - LLM run results and summaries
- [scripts/README.md](scripts/README.md) - training configs and evaluation artifacts
- [configs/README.md](configs/README.md) - hyperparameter provenance
- [threshold-audit/results.md](threshold-audit/results.md) - routing findings
- [reports/esp32/README.md](reports/esp32/README.md) and [ESP32_RESULTS.md](ESP32_RESULTS.md) - testbed runs