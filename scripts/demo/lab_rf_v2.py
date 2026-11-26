"""Train/freeze/evaluate v2 on independent ESP32 sessions with harder controls."""
import argparse
from datetime import datetime, timezone
import json
import importlib.metadata
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
from scripts.demo import lab_context, lab_context_v2 as context
from scripts.demo.lab_rf import read_runs, scores, metrics, sha, THRESHOLD

LABELS = {s: 'Normal' for s in ['normal', 'burst', 'unavailable', 'multiservice', 'healthcheck']}
LABELS.update({s: 'PortScan' for s in ['scan', 'openscan', 'slow_scan']})


def read(paths):
    return read_runs(paths, context_module=context, label_policy=LABELS, require_lifecycle=True)


def measure(bundle, samples, live=False):
    probabilities = scores(bundle, samples)
    result = metrics(samples, probabilities, live_emission=live, label_policy=LABELS)
    # Binary argmax has a different cutoff from alert policy; disclose both.
    actual = [s['label'] == 'PortScan' for s in samples]
    result['argmax_confusion_matrix_normal_scan'] = confusion_matrix(actual, probabilities > .5, labels=[False, True]).tolist()
    return result


def train(args):
    train_rows, train_manifest = read(args.train)
    val_rows, val_manifest = read(args.validation)
    if len(train_manifest) < 2 or {m['pcap_sha256'] for m in train_manifest} & {m['pcap_sha256'] for m in val_manifest}:
        raise ValueError('Require >=2 training sessions and disjoint validation')
    if set(s['scenario'] for s in train_rows) != set(LABELS):
        raise ValueError('Missing required hard-control training scenario')
    features = context.LAB_FEATURES
    X = np.array([[s['values'][f] for f in features] for s in train_rows], dtype=np.float32)
    y = [s['label'] for s in train_rows]
    model = RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=2,
                                   max_features=None, class_weight=None, random_state=42, n_jobs=4)
    model.fit(X, y)
    contract = dict(version=context.VERSION, features=features,
                    extractor_sha256=sha(ROOT / 'scripts/demo/flow_features.py'),
                    context_sha256=sha(context.__file__), legacy_context_sha256=sha(lab_context.__file__),
                    lifecycle_sha256=sha(ROOT / 'scripts/demo/flow_lifecycle.py'), close_grace_ms=250)
    bundle = dict(model=model, features=features, target='lab_scenario_label', classes=list(model.classes_),
                  name='ESP32 Lab RF v2 (Normal / PortScan)', lab_contract=contract, threshold=THRESHOLD,
                  training_manifest=train_manifest, validation_manifest=val_manifest)
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(), contract=contract,
                  versions={name: importlib.metadata.version(name) for name in ['numpy', 'scikit-learn', 'joblib']},
                  parameters=model.get_params(), trainer_sha256=sha(__file__), label_policy=LABELS,
                  train=train_manifest, validation=val_manifest, threshold=THRESHOLD,
                  training_metrics=measure(bundle, train_rows), validation_metrics=measure(bundle, val_rows),
                  feature_importances=dict(zip(features, map(float, model.feature_importances_))))
    args.out.mkdir(parents=True, exist_ok=False)
    joblib.dump(bundle, args.out / 'RandomForest.joblib')
    report['model_sha256'] = sha(args.out / 'RandomForest.joblib')
    (args.out / 'training.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


def evaluate(args):
    bundle = joblib.load(args.model)
    rows, manifests = read(args.runs)
    forbidden = {m['pcap_sha256'] for m in bundle['training_manifest'] + bundle['validation_manifest']}
    if forbidden & {m['pcap_sha256'] for m in manifests}:
        raise ValueError('Test overlaps training/validation')
    if bundle['lab_contract']['context_sha256'] != sha(context.__file__):
        raise ValueError('Model context mismatch')
    old = joblib.load(ROOT / 'models/experiments/esp32_lab_rf_v1/RandomForest.joblib')
    live = all(json.loads((p / 'summary.json').read_text())['model_sha256'] == sha(args.model) for p in args.runs)
    report = dict(model_sha256=sha(args.model), threshold=THRESHOLD, heldout_runs=manifests,
                  v2=measure(bundle, rows, live), v1=measure(old, rows),
                  comparison='Both models scored on identical held-out captures; latency is measured only for live v2.',
                  limitations='Single ESP32/PC in one lab. Scenario phases separated by 11s to clear context. No concurrent mixed workload, malware, DoS, MITM or scans slower than tested intervals. Early probes are included as misses.')
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'evaluation.json').write_text(json.dumps(report, indent=2))
    probabilities, old_probabilities = scores(bundle, rows), scores(old, rows)
    with (args.out / 'predictions.jsonl').open('w') as handle:
        for s, prob, old_prob in zip(rows, probabilities, old_probabilities):
            handle.write(json.dumps({k: s[k] for k in ['run', 'flow_id', 'scenario', 'label']} |
                                    dict(v2_score=float(prob), v1_score=float(old_prob))) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    fit = sub.add_parser('train')
    fit.add_argument('--train', type=Path, nargs='+', required=True)
    fit.add_argument('--validation', type=Path, nargs='+', required=True)
    fit.add_argument('--out', type=Path, required=True)
    ev = sub.add_parser('evaluate')
    ev.add_argument('--model', type=Path, required=True)
    ev.add_argument('--runs', type=Path, nargs='+', required=True)
    ev.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    train(args) if args.command == 'train' else evaluate(args)
