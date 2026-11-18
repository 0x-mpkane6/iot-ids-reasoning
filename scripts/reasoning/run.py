"""Run the LLM reasoning layer (Algorithm 1) on real IoTID20 flows and a trained IDS.

Offline (default) uses MockLLM; --live calls an OpenAI-compatible endpoint set via
THINKFAST_LLM_API_KEY (+ optional THINKFAST_LLM_MODEL, THINKFAST_LLM_BASE_URL).
"""
import argparse
import json
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="Trying to unpickle estimator")
warnings.filterwarnings("ignore", message="X does not have valid feature names")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from reasoning.config import Config
from reasoning.detector import MLBasedIDS
from reasoning.integrations import iotid20
from reasoning.llm_client import MockLLM, OpenAICompatibleLLM
from reasoning.pipeline import SemanticIDSPipeline


def build_llm(live, llm_cfg, no_system=False):
    if not live:
        return MockLLM(), "MockLLM (offline)"
    key = os.environ.get("THINKFAST_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        sys.exit("ERROR: --live needs THINKFAST_LLM_API_KEY (or OPENAI_API_KEY)")
    base = os.environ.get("THINKFAST_LLM_BASE_URL", llm_cfg.get("base_url"))
    model = os.environ.get("THINKFAST_LLM_MODEL", llm_cfg.get("model"))
    if not base or not model:
        sys.exit("ERROR: --live needs llm.base_url and llm.model (in config, or "
                 "THINKFAST_LLM_BASE_URL / THINKFAST_LLM_MODEL)")
    client = OpenAICompatibleLLM(api_key=key, base_url=base, model=model, timeout=180.0,
                                 no_system=no_system, use_json_mode=not no_system)
    tag = " [gemma-mode]" if no_system else ""
    return client, f"{model} @ {base}{tag}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/reasoning.json")
    parser.add_argument("--model", default="RandomForest", choices=list(iotid20.MODEL_BUNDLES))
    parser.add_argument("--bundle", type=Path, default=None)
    parser.add_argument("--processed-dir", type=Path,
                        default=ROOT / "dataset/processed/iotid20")
    parser.add_argument("--rows", type=int, default=8)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--mode", choices=["zero-shot", "few-shot", "cot"], default="cot")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--no-system", action="store_true",
                        help="Gemma/llama.cpp mode: no system role, no json_object, extract JSON from prose")
    args = parser.parse_args()

    raw = json.loads(Path(args.config).read_text(encoding="utf-8")) if args.config.exists() else {}
    config = Config.from_dict(raw)

    bundle_path = args.bundle or (ROOT / iotid20.MODEL_BUNDLES[args.model])
    if not Path(bundle_path).exists():
        sys.exit(f"ERROR: model bundle not found: {bundle_path}\n"
                 f"Only RandomForest ships a binary; retrain others with scripts/{args.model}/train.py.")

    bundle = iotid20.load_bundle(bundle_path)
    model, features = bundle["model"], bundle["features"]
    detector = MLBasedIDS(model, benign_label="Normal")
    normalizer = iotid20.identity_normalizer(len(features))
    llm, llm_name = build_llm(args.live, raw.get("llm", {}), args.no_system)

    pipe = SemanticIDSPipeline(detector=detector, normalizer=normalizer, llm=llm,
                               config=config, reasoning_mode=args.mode,
                               context_resolver=iotid20.describe)

    test_csv = iotid20.ensure_test_csv(args.processed_dir)
    rows = iotid20.read_rows(test_csv, features, limit=args.rows, offset=args.offset)
    print(f"IDS: {args.model} | {len(features)} features | classes={list(model.classes_)}")
    print(f"LLM: {llm_name} | mode={args.mode} | rows={len(rows)}\n")

    triggered = accepted = correct = 0
    for vec, true_label, row_id in rows:
        try:
            res = pipe.process(vec)
        except Exception as exc:
            print(f"row {row_id:>6} | ERROR: {exc}\n")
            continue
        det = res.detection
        match = "OK " if det.label == true_label else "DIFF"
        correct += det.label == true_label
        print(f"row {row_id:>6} | true={true_label:<18} | pred={det.label:<18} "
              f"({match}) | s_t={det.anomaly_score:.3f}")
        if not res.triggered:
            print("            benign -> LLM not called (s_t < tau_alert)\n")
            continue
        triggered += 1
        r = res.llm_response
        accepted += res.accepted
        decision = "ACCEPTED" if res.accepted else "REJECTED"
        mitig = r.mitigation[0] if r.mitigation else "-"
        lat_ok = res.total_latency_s <= config.constraints.t_max_s
        print(f"            LLM: {r.label} | conf={r.confidence} | sev={r.severity.value} | {decision}")
        print(f"            mitigation: {mitig}")
        print(f"            prompt={res.prompt.size_bytes}B (<= {config.constraints.prompt_max_bytes}) "
              f"| T_t={res.total_latency_s:.2f}s (eq.30 <= {config.constraints.t_max_s}: {lat_ok})\n")

    print("-" * 64)
    print(f"IDS label match: {correct}/{len(rows)} | alerts triggered: {triggered} "
          f"| LLM accepted: {accepted}")
    print("NOTE: CPU/energy telemetry is near-idle on single-row inference; realistic "
          "values need live attack traffic on the gateway.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
