"""Batch-evaluate the reasoning layer on a stratified sample of IoTID20 flows.

Concurrency + retry + incremental JSONL checkpoint so a long run survives a flaky
gateway. Writes reports/reasoning/batch/{results.jsonl,results.csv,summary.md}.
Needs THINKFAST_LLM_API_KEY; endpoint from configs/reasoning.json (base_url).
"""
import argparse
import csv
import json
import os
import sys
import time
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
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
from reasoning.telemetry import TelemetryCollector

CLASSES = ["Normal", "DoS", "Mirai", "Scan", "MITM ARP Spoofing"]


def build_sample(frame, how, per_class, total, seed):
    if how == "all":
        return frame
    rng = np.random.default_rng(seed)
    idx = []
    if how == "balanced":
        for c in CLASSES:
            pool = frame.index[frame["Cat"] == c].to_numpy()
            take = min(per_class, len(pool))
            idx.extend(rng.choice(pool, size=take, replace=False).tolist())
    else:
        counts = frame["Cat"].value_counts()
        for c in CLASSES:
            pool = frame.index[frame["Cat"] == c].to_numpy()
            take = min(int(round(total * counts.get(c, 0) / len(frame))), len(pool))
            idx.extend(rng.choice(pool, size=take, replace=False).tolist())
    return frame.loc[idx]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=ROOT / "configs/reasoning.json")
    p.add_argument("--model", default="ds-flash")
    p.add_argument("--bundle", type=Path, default=ROOT / iotid20.MODEL_BUNDLES["RandomForest"])
    p.add_argument("--processed-dir", type=Path, default=ROOT / "dataset/processed/iotid20")
    p.add_argument("--out-dir", type=Path, default=ROOT / "reports/reasoning/batch")
    p.add_argument("--sample", choices=["balanced", "proportional", "all"], default="balanced")
    p.add_argument("--per-class", type=int, default=200)
    p.add_argument("--total", type=int, default=1000)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--retries", type=int, default=2)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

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
    llm = OpenAICompatibleLLM(api_key=key, base_url=base_url, model=args.model, timeout=120.0)
    pipe = SemanticIDSPipeline(detector=detector, normalizer=normalizer, llm=llm,
                               config=config, telemetry=TelemetryCollector(cpu_interval=0),
                               context_resolver=iotid20.describe)

    frame = pd.read_csv(iotid20.ensure_test_csv(args.processed_dir),
                        usecols=["row_id", "Cat", *features])
    sample = build_sample(frame, args.sample, args.per_class, args.total, args.seed)
    rows = sample.to_dict("records")
    print(f"model={args.model} | endpoint={base_url} | sample={args.sample} "
          f"| n={len(rows)} | workers={args.workers}", flush=True)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jsonl = out / "results.jsonl"
    jsonl.write_text("", encoding="utf-8")

    def work(rec):
        vec = np.array([float(rec[f]) for f in features], dtype="float32")
        last = None
        for attempt in range(args.retries + 1):
            try:
                res = pipe.process(vec)
                r = res.llm_response
                return {"true_class": rec["Cat"], "row_id": int(rec["row_id"]),
                        "rf_pred": res.detection.label,
                        "rf_correct": res.detection.label == rec["Cat"],
                        "anomaly_score": round(res.detection.anomaly_score, 4),
                        "triggered": res.triggered,
                        "accepted": res.accepted if res.triggered else None,
                        "llm_label": r.label if r else None,
                        "confidence": r.confidence if r else None,
                        "severity": r.severity.value if r else None,
                        "latency_s": round(res.total_latency_s, 2) if res.triggered else None,
                        "constraint_t_ok": (res.total_latency_s <= tmax) if res.triggered else None,
                        "mitigation": (r.mitigation[0] if r and r.mitigation else None),
                        "error": None}
            except Exception as e:
                last = str(e)[:150]
                if attempt < args.retries:
                    time.sleep(2 * (attempt + 1))
        return {"true_class": rec["Cat"], "row_id": int(rec["row_id"]), "triggered": True,
                "accepted": False, "error": last, "llm_label": None, "confidence": None,
                "severity": None, "latency_s": None, "rf_pred": None, "rf_correct": None,
                "anomaly_score": None, "constraint_t_ok": None, "mitigation": None}

    records, done, t0 = [], 0, time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as ex, jsonl.open("a", encoding="utf-8") as jf:
        futs = {ex.submit(work, rec): rec for rec in rows}
        for fut in as_completed(futs):
            rec = fut.result()
            records.append(rec)
            jf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            jf.flush()
            done += 1
            if done % 25 == 0 or done == len(rows):
                errs = sum(1 for r in records if r.get("error"))
                print(f"  {done}/{len(rows)} done | errors={errs} "
                      f"| elapsed={time.perf_counter()-t0:.0f}s", flush=True)

    # aggregate per class (LLM-triggered rows only)
    agg = {}
    for c in CLASSES:
        rc = [r for r in records if r["true_class"] == c]
        trig = [r for r in rc if r.get("triggered")]
        ok = [r for r in trig if not r.get("error")]
        acc = [r for r in ok if r.get("accepted")]
        confs = [r["confidence"] for r in acc if r.get("confidence") is not None]
        lats = [r["latency_s"] for r in ok if r.get("latency_s") is not None]
        sev = defaultdict(int)
        for r in acc:
            sev[r.get("severity")] += 1
        agg[c] = {"n": len(rc), "rf_correct": sum(bool(r.get("rf_correct")) for r in rc),
                  "triggered": len(trig), "llm_ok": len(ok), "llm_error": len(trig) - len(ok),
                  "accepted": len(acc),
                  "avg_confidence": round(float(np.mean(confs)), 3) if confs else None,
                  "avg_latency_s": round(float(np.mean(lats)), 1) if lats else None,
                  "severity": dict(sev)}

    cols = ["true_class", "row_id", "rf_pred", "rf_correct", "anomaly_score", "triggered",
            "accepted", "llm_label", "confidence", "severity", "latency_s",
            "constraint_t_ok", "mitigation", "error"]
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows([{k: r.get(k) for k in cols} for r in records])
    (out / "results.json").write_text(json.dumps(
        {"model": args.model, "endpoint": base_url, "sample": args.sample,
         "n": len(records), "elapsed_s": round(time.perf_counter() - t0, 1),
         "aggregate": agg, "records": records}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")

    md = [f"# Reasoning layer batch eval — {args.model}", "",
          f"Endpoint `{base_url}` · sample `{args.sample}` · n={len(records)} · "
          f"elapsed {round(time.perf_counter()-t0)}s", "",
          "| class | n | RF✓ | alert | LLM ok | err | accept | avg conf | avg T_t(s) | severity |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in CLASSES:
        a = agg[c]
        md.append(f"| {c} | {a['n']} | {a['rf_correct']} | {a['triggered']} | {a['llm_ok']} "
                  f"| {a['llm_error']} | {a['accepted']} | {a['avg_confidence']} "
                  f"| {a['avg_latency_s']} | {a['severity']} |")
    md += ["", "Note: T_t > 1.5 s is remote-LLM latency (eq.30). 'alert' = rows with "
           "s_t >= tau_alert that invoke the LLM; benign rows are filtered by the IDS first."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nSaved {out}/results.{{jsonl,csv,json}} + summary.md")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
