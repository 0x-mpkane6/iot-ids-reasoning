"""Compare multiple live LLMs on one real IoTID20 flow per class (for the report).

Needs THINKFAST_LLM_API_KEY; endpoint/model list come from configs/reasoning.json
(base_url) and --models. Prints a per-class, per-model comparison table.
"""
import argparse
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

from reasoning.config import Config
from reasoning.detector import MLBasedIDS
from reasoning.integrations import iotid20
from reasoning.llm_client import OpenAICompatibleLLM
from reasoning.pipeline import SemanticIDSPipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/reasoning.json")
    parser.add_argument("--models", default="ds-flash,gemini-flash-high")
    parser.add_argument("--bundle", type=Path,
                        default=ROOT / iotid20.MODEL_BUNDLES["RandomForest"])
    parser.add_argument("--processed-dir", type=Path,
                        default=ROOT / "dataset/processed/iotid20")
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

    bundle = iotid20.load_bundle(args.bundle)
    features, classes = bundle["features"], bundle["classes"]
    detector = MLBasedIDS(bundle["model"], benign_label="Normal")
    normalizer = iotid20.identity_normalizer(len(features))

    csv_path = iotid20.ensure_test_csv(args.processed_dir)
    frame = pd.read_csv(csv_path, usecols=["row_id", "Cat", *features])
    sample = []
    for cls in ["Normal", "DoS", "Mirai", "Scan", "MITM ARP Spoofing"]:
        sub = frame[frame["Cat"] == cls].head(args.per_class)
        sample.extend(sub.to_dict("records"))

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    pipes = {}
    for m in models:
        llm = OpenAICompatibleLLM(api_key=key, base_url=base_url, model=m, timeout=90.0)
        pipes[m] = SemanticIDSPipeline(detector=detector, normalizer=normalizer, llm=llm,
                                       config=config, reasoning_mode=args.mode,
                                       context_resolver=iotid20.describe)

    print(f"Endpoint: {base_url} | models: {models} | mode={args.mode}")
    print(f"Rows: {len(sample)} (first {args.per_class}/class) | IDS: RandomForest\n")

    tmax = config.constraints.t_max_s
    for rec in sample:
        vec = __import__("numpy").array([float(rec[f]) for f in features], dtype="float32")
        det = detector.detect(normalizer.transform(vec))
        ok = "OK " if det.label == rec["Cat"] else "DIFF"
        trig = det.anomaly_score >= config.constraints.tau_alert
        print(f"[true={rec['Cat']:<18}] row {rec['row_id']} | RF={det.label} ({ok}) "
              f"| s_t={det.anomaly_score:.3f} | trigger={'Y' if trig else 'N'}")
        if not trig:
            print("      benign -> LLM not called\n")
            continue
        for m in models:
            t0 = time.perf_counter()
            try:
                res = pipes[m].process(vec)
                r = res.llm_response
                lat = res.total_latency_s
                dec = "ACC" if res.accepted else "REJ"
                mit = (r.mitigation[0] if r.mitigation else "-")[:70]
                lat_ok = "ok" if lat <= tmax else f">{tmax}s"
                print(f"      {m:<18}| {r.label[:34]:<34} | conf={r.confidence} "
                      f"| {r.severity.value:<8} | {dec} | {lat:5.1f}s({lat_ok})")
                print(f"      {'':<18}| mitigation: {mit}")
            except Exception as exc:
                print(f"      {m:<18}| ERROR: {str(exc)[:80]} ({time.perf_counter()-t0:.1f}s)")
        print()

    print("-" * 70)
    print("NOTE: T_t > 1.5s is remote-LLM latency (eq.30), not a pipeline defect. "
          "CPU/energy telemetry is near-idle on single-row inference.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
