"""Compare live LLMs on one real IoTID20 flow per class and SAVE the results.

Needs THINKFAST_LLM_API_KEY; endpoint comes from configs/reasoning.json (base_url).
Writes reports/reasoning/{results.json,results.csv,summary.md} for the report.
"""
import argparse
import csv
import json
import os
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="Trying to unpickle estimator")
warnings.filterwarnings("ignore", message="X does not have valid feature names")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np

from reasoning.config import Config
from reasoning.detector import MLBasedIDS
from reasoning.integrations import iotid20
from reasoning.llm_client import OpenAICompatibleLLM
from reasoning.pipeline import SemanticIDSPipeline

CLASSES = ["Normal", "DoS", "Mirai", "Scan", "MITM ARP Spoofing"]
COLUMNS = ["true_class", "row_id", "rf_pred", "rf_correct", "anomaly_score",
           "triggered", "model", "llm_label", "confidence", "severity",
           "accepted", "latency_s", "constraint_t_ok", "mitigation"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/reasoning.json")
    parser.add_argument("--models", default="ds-flash,gemini-flash-high")
    parser.add_argument("--bundle", type=Path,
                        default=ROOT / iotid20.MODEL_BUNDLES["RandomForest"])
    parser.add_argument("--processed-dir", type=Path,
                        default=ROOT / "dataset/processed/iotid20")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports/reasoning")
    parser.add_argument("--per-class", type=int, default=1)
    parser.add_argument("--mode", choices=["zero-shot", "few-shot", "cot"], default="cot")
    args = parser.parse_args()

    key = os.environ.get("THINKFAST_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        sys.exit("ERROR: set THINKFAST_LLM_API_KEY")
    import pandas as pd

    raw = json.loads(Path(args.config).read_text(encoding="utf-8"))
    config = Config.from_dict(raw)
    base_url = os.environ.get("THINKFAST_LLM_BASE_URL", raw.get("llm", {}).get("base_url"))
    tmax = config.constraints.t_max_s

    bundle = iotid20.load_bundle(args.bundle)
    features = bundle["features"]
    detector = MLBasedIDS(bundle["model"], benign_label="Normal")
    normalizer = iotid20.identity_normalizer(len(features))

    frame = pd.read_csv(iotid20.ensure_test_csv(args.processed_dir),
                        usecols=["row_id", "Cat", *features])
    sample = []
    for cls in CLASSES:
        sample.extend(frame[frame["Cat"] == cls].head(args.per_class).to_dict("records"))

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    pipes = {m: SemanticIDSPipeline(
        detector=detector, normalizer=normalizer,
        llm=OpenAICompatibleLLM(api_key=key, base_url=base_url, model=m, timeout=120.0),
        config=config, reasoning_mode=args.mode, context_resolver=iotid20.describe)
        for m in models}

    print(f"Endpoint: {base_url} | models: {models} | rows: {len(sample)}\n")
    records = []
    for rec in sample:
        vec = np.array([float(rec[f]) for f in features], dtype="float32")
        det = detector.detect(normalizer.transform(vec))
        trig = det.anomaly_score >= config.constraints.tau_alert
        base = {"true_class": rec["Cat"], "row_id": rec["row_id"], "rf_pred": det.label,
                "rf_correct": det.label == rec["Cat"],
                "anomaly_score": round(det.anomaly_score, 4), "triggered": trig}
        print(f"[{rec['Cat']:<18}] RF={det.label} s_t={det.anomaly_score:.3f} trig={'Y' if trig else 'N'}")
        if not trig:
            records.append({**base, "model": "-", "llm_label": "", "confidence": "",
                            "severity": "", "accepted": "", "latency_s": "",
                            "constraint_t_ok": "", "mitigation": ""})
            continue
        for m in models:
            try:
                res = pipes[m].process(vec)
                r = res.llm_response
                rowrec = {**base, "model": m, "llm_label": r.label,
                          "confidence": r.confidence, "severity": r.severity.value,
                          "accepted": res.accepted, "latency_s": round(res.total_latency_s, 1),
                          "constraint_t_ok": res.total_latency_s <= tmax,
                          "mitigation": (r.mitigation[0] if r.mitigation else "")}
                print(f"   {m:<18} {r.label[:30]:<30} conf={r.confidence} {r.severity.value:<8} "
                      f"{'ACC' if res.accepted else 'REJ'} {res.total_latency_s:.1f}s")
            except Exception as exc:
                rowrec = {**base, "model": m, "llm_label": f"ERROR: {str(exc)[:60]}",
                          "confidence": "", "severity": "", "accepted": False,
                          "latency_s": "", "constraint_t_ok": "", "mitigation": ""}
                print(f"   {m:<18} ERROR: {str(exc)[:70]}")
            records.append(rowrec)
        print()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps({"endpoint": base_url, "models": models, "mode": args.mode,
                    "records": records}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(records)
    md = ["# Reasoning layer — live results", "",
          f"Endpoint `{base_url}` · models {models} · mode `{args.mode}`", "",
          "| true | row | RF | s_t | trig | model | LLM label | conf | sev | acc | T_t(s) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in records:
        md.append(f"| {r['true_class']} | {r['row_id']} | {r['rf_pred']} | {r['anomaly_score']} "
                  f"| {'Y' if r['triggered'] else 'N'} | {r['model']} | {r['llm_label']} "
                  f"| {r['confidence']} | {r['severity']} | {r['accepted']} | {r['latency_s']} |")
    md += ["", "Note: T_t > 1.5 s is remote-LLM latency (eq.30), not a pipeline defect; "
           "CPU/energy telemetry is near-idle on single-row inference."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Saved: {out}/results.json, results.csv, summary.md ({len(records)} records)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
