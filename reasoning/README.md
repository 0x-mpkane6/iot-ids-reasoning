# reasoning/ — LLM reasoning layer (Tier 2)

Reproduces **Algorithm 1** of *Think Fast*: the edge gateway runs a lightweight
ML-IDS (Tier 1, `models/`), and only when an anomaly crosses the alert threshold
does it send a compact, signed telemetry snapshot to an LLM for semantic reasoning
(refined label, confidence, severity, mitigation). This layer wires that pipeline
onto the trained IDS bundles and IoTID20 flows already in this repo.

## Pipeline (maps 1:1 to the paper)

`extract → normalize → classify (anomaly s_t = 1 − P(Normal)) → if s_t ≥ τ_alert:
collect telemetry → normalize → build prompt (≤ 1.2 kB) → hash integrity → LLM →
accept iff confidence ≥ γ_min → log + mitigate`, under latency ≤ 1.5 s and energy
≤ 100 J per cycle. Constants live in `../configs/reasoning.json`.

| Module | Paper section |
|---|---|
| `features.py` | IV-A — normalization, entropy feature |
| `detector.py` | IV-B — anomaly score (eq. 11/13) |
| `telemetry.py` | IV-C — telemetry + energy model (eq. 17–19, 29) |
| `prompt.py` | IV-D/E — prompt build, size bound, integrity hash (eq. 20–26) |
| `llm_client.py` | IV-E — MockLLM (offline) + OpenAICompatibleLLM (live) |
| `pipeline.py` | IV-F — Algorithm 1 orchestration |
| `integrations/iotid20.py` | adapter: IoTID20 context R(y_t) + bundle/CSV loaders |

## Run

```bash
# Offline (MockLLM) on real RandomForest + IoTID20 test flows:
python scripts/reasoning/run.py --rows 8

# Live (OpenAI-compatible endpoint). Endpoint/model are in configs/reasoning.json;
# the API key is passed via env only (never commit it):
export THINKFAST_LLM_API_KEY=sk-...
python scripts/reasoning/run.py --rows 3 --live                      # default model (configs/reasoning.json)
THINKFAST_LLM_MODEL=gemini-flash-high python scripts/reasoning/run.py --rows 3 --live
# Verified-working free models on the gateway: ds-flash (~3-7s), gemini-flash-high
# (~8-32s). Remote LLM latency exceeds the paper's T_t <= 1.5s (eq.30) — that is the
# external model's speed, not a pipeline defect.

# Tests:
pytest tests/test_reasoning.py -q
```

For live comparisons, use `scripts/reasoning/compare.py`. For a new stratified or full test-set run, use `scripts/reasoning/batch_eval.py`; `scripts/reasoning/resume_eval.py` expects a `results.jsonl` checkpoint. The imported ZIP has final JSON/CSV reports but no JSONL checkpoints. See [`reports/README.md`](../reports/README.md#kết-quả-reasoning-layer-từ-full-run) for the archived runs and interpretation.

`--model` selects the IDS bundle (default `RandomForest`, the only binary shipped;
retrain the others with `scripts/<Model>/train.py` to use them here). `test.csv` is
auto-extracted from `dataset/processed/iotid20/IoTID20-79-feat.zip` on first run.

## Honest caveats

- Energy is a CPU-power estimate (`EnergyModel`), not a wattmeter; CPU/energy
  telemetry is near-idle on single-row inference. Realistic figures need live
  attack traffic on an actual gateway.
- With MockLLM, confidence tracks the anomaly value deterministically — it is a
  harness for the pipeline, not a real reasoner. Use `--live` for real LLM output.
- The IDS models expect RAW features (`scaling="none"`), so the adapter injects an
  identity normalizer; do not re-apply z-scoring.
