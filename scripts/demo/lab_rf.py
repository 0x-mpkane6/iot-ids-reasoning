"""Train/evaluate a separate ESP32 lab RF with capture-session isolation.

Normal includes successful telemetry, bounded bursts and single-port service
failure retries. PortScan is a controlled multi-port probe, not malware/DoS.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
import warnings

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from scripts.demo.lab_context import LAB_FEATURES, VERSION

LABELS = {'normal': 'Normal', 'burst': 'Normal', 'unavailable': 'Normal', 'scan': 'PortScan'}
THRESHOLD = .70


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_runs(paths, context_module=None, label_policy=None, require_lifecycle=False):
    from scripts.demo import lab_context
    context_module = context_module or lab_context
    label_policy = label_policy or LABELS
    samples, manifests = [], []
    for path in paths:
        path = path.resolve()
        summary = json.loads((path / 'summary.json').read_text())
        if summary['source'] != 'real_esp32_wifi' or not summary.get('http_delivery_complete'):
            raise ValueError(f'{path}: not a completed hardware capture')
        if sha(path / 'traffic.pcapng') != summary['pcap_sha256']:
            raise ValueError('PCAP hash mismatch')
        if summary.get('context_sha256') != sha(context_module.__file__):
            raise ValueError('Context extractor contract mismatch')
        if require_lifecycle and (summary.get('flow_lifecycle') != 'receipt_clock_drain_v1' or summary.get('close_grace_ms') != 250):
            raise ValueError('Unapproved flow lifecycle; diagnostic captures cannot be used')
        if require_lifecycle and (summary.get('lifecycle_sha256') != sha(ROOT / 'scripts/demo/flow_lifecycle.py') or
                                  summary.get('legacy_context_sha256') != sha(lab_context.__file__)):
            raise ValueError('Lifecycle/context dependency hash mismatch')
        if summary['extractor_sha256'] != sha(ROOT / 'scripts/demo/flow_features.py'):
            raise ValueError('Flow extractor contract mismatch')
        with (path / 'features.csv').open() as handle:
            rows = {r['flow_id']: r for r in csv.DictReader(handle)}
        predictions = [json.loads(line) for line in (path / 'predictions.jsonl').read_text().splitlines()]
        if require_lifecycle and len({p['stream'] for p in predictions}) != len(predictions):
            raise ValueError('Fragmented TCP streams in short-session lab data')
        if len(rows) != len(predictions):
            raise ValueError('Feature/prediction row mismatch')
        for p in predictions:
            if p['scenario'] not in label_policy:
                raise ValueError('Missing independent scenario annotation')
            values = {f: float(v) for f, v in rows[p['flow_id']].items() if f != 'flow_id'}
            if not np.isfinite(list(values.values())).all():
                raise ValueError('Non-finite features')
            samples.append(dict(run=path.name, flow_id=p['flow_id'], values=values,
                                label=label_policy[p['scenario']], scenario=p['scenario'],
                                timestamp=p['first_packet_epoch'],
                                emitted_epoch=p['emitted_epoch']))
        manifests.append(dict(run=path.name, pcap_sha256=summary['pcap_sha256'],
                              features_sha256=sha(path / 'features.csv'),
                              predictions_sha256=sha(path / 'predictions.jsonl'),
                              scenarios_sha256=sha(path / 'scenarios.json'),
                              flows=len(predictions)))
    if len({m['pcap_sha256'] for m in manifests}) != len(manifests):
        raise ValueError('Repeated capture in split')
    return samples, manifests


def scores(bundle, samples):
    X = np.asarray([[s['values'][f] for f in bundle['features']] for s in samples], dtype=np.float32)
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='X does not have valid feature names')
        probabilities = bundle['model'].predict_proba(X)
    normal = list(bundle['model'].classes_).index('Normal')
    return 1 - probabilities[:, normal]


def metrics(samples, probabilities, live_emission=False, label_policy=None):
    label_policy = label_policy or LABELS
    actual = np.array([s['label'] == 'PortScan' for s in samples])
    predicted = probabilities >= THRESHOLD
    tn, fp, fn, tp = confusion_matrix(actual, predicted, labels=[False, True]).ravel()
    precision, recall, f1, _ = precision_recall_fscore_support(actual, predicted, average='binary', zero_division=0)
    episodes = []
    for run, scenario in sorted({(s['run'], s['scenario']) for s in samples if s['label'] == 'PortScan'}):
        indices = [i for i, s in enumerate(samples) if s['run'] == run and s['scenario'] == scenario]
        if not indices:
            continue
        hits = [i for i in indices if predicted[i]]
        episodes.append(dict(run=run, scenario=scenario, detected=bool(hits),
                             first_alert_probe_number=indices.index(hits[0]) + 1 if hits else None,
                             live_delay_s=samples[hits[0]]['emitted_epoch'] - samples[indices[0]]['timestamp'] if hits and live_emission else None))
    return dict(flows=len(samples), confusion_matrix_normal_scan=[[int(tn), int(fp)], [int(fn), int(tp)]],
                false_positive_rate=float(fp / (fp + tn)) if fp + tn else None,
                scan_precision=float(precision), scan_recall=float(recall), scan_f1=float(f1),
                by_scenario={name: dict(flows=sum(s['scenario'] == name for s in samples),
                                       alerts=int(sum(predicted[i] for i, s in enumerate(samples) if s['scenario'] == name)))
                             for name in label_policy},
                scan_episodes=episodes,
                note='Per-flow metrics include early probes before enough temporal evidence; no warmup rows excluded. Episode delay includes existing gateway idle timeout and inference.')


def train(args):
    training, train_manifest = read_runs(args.train)
    validation, val_manifest = read_runs(args.validation)
    if {m['pcap_sha256'] for m in train_manifest} & {m['pcap_sha256'] for m in val_manifest}:
        raise ValueError('Train/validation capture overlap')
    if len(train_manifest) < 2:
        raise ValueError('At least two independent training captures required')
    if set(s['scenario'] for s in training) != set(LABELS):
        raise ValueError('Training requires benign burst and unavailable controls as well as scan')
    X = np.array([[s['values'][f] for f in LAB_FEATURES] for s in training], dtype=np.float32)
    y = np.array([s['label'] for s in training])
    model = RandomForestClassifier(n_estimators=200, max_depth=4, min_samples_leaf=3,
                                   max_features=None, class_weight='balanced', random_state=42, n_jobs=4)
    model.fit(X, y)
    contract = dict(version=VERSION, features=LAB_FEATURES,
                    extractor_sha256=sha(ROOT / 'scripts/demo/flow_features.py'),
                    context_sha256=sha(ROOT / 'scripts/demo/lab_context.py'))
    bundle = dict(model=model, features=LAB_FEATURES, target='lab_scenario_label',
                  classes=list(model.classes_), name='ESP32 Lab RF v1 (Normal / PortScan)',
                  lab_contract=contract, threshold=THRESHOLD,
                  training_manifest=train_manifest, validation_manifest=val_manifest)
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(),
                  trainer_sha256=sha(Path(__file__)),
                  versions={name: importlib.metadata.version(name) for name in ['numpy', 'scikit-learn', 'joblib']},
                  model_name=bundle['name'], parameters=model.get_params(), threshold=THRESHOLD,
                  contract=contract, train=train_manifest, validation=val_manifest,
                  label_policy=LABELS, training_metrics=metrics(training, scores(bundle, training)),
                  validation_metrics=metrics(validation, scores(bundle, validation)),
                  feature_importances=dict(zip(LAB_FEATURES, map(float, model.feature_importances_))),
                  limitations=['Small single-device lab, not production performance or IoTID20 accuracy.',
                               'Binary Normal/PortScan only; no DoS, Mirai or MITM claims.',
                               'No random row split; validation is a separate capture; test captures must be new.',
                               'Unsuccessful first probe can be indistinguishable from a benign failed connection.'])
    args.out.mkdir(parents=True, exist_ok=False)
    path = args.out / 'RandomForest.joblib'
    joblib.dump(bundle, path)
    report['model_sha256'] = sha(path)
    (args.out / 'training.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


def evaluate(args):
    bundle = joblib.load(args.model)
    samples, manifests = read_runs(args.runs)
    forbidden = {m['pcap_sha256'] for m in bundle['training_manifest'] + bundle['validation_manifest']}
    if forbidden & {m['pcap_sha256'] for m in manifests}:
        raise ValueError('Holdout overlaps training/validation capture')
    if bundle['lab_contract']['context_sha256'] != sha(ROOT / 'scripts/demo/lab_context.py'):
        raise ValueError('Model/extractor mismatch')
    if bundle['lab_contract']['extractor_sha256'] != sha(ROOT / 'scripts/demo/flow_features.py'):
        raise ValueError('Model/flow extractor mismatch')
    baseline = joblib.load(ROOT / 'models/RandomForest/RandomForest.joblib')
    lab_scores, baseline_scores = scores(bundle, samples), scores(baseline, samples)
    live_matches = all(json.loads((p / 'summary.json').read_text())['model_sha256'] == sha(args.model) for p in args.runs)
    report = dict(model_sha256=sha(args.model), threshold=THRESHOLD, heldout_runs=manifests,
                  lab=metrics(samples, lab_scores, live_emission=live_matches), baseline=metrics(samples, baseline_scores),
                  baseline_comparison='Binary alert/no alert comparison. Baseline attack categories are not counted as correct PortScan labels.',
                  limitations='Small controlled sessions on one ESP32 and PC. Burst and unavailable are benign by lab design. No generalization claim to unseen devices, attacks, benign multi-service activity, or real networks.')
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / 'evaluation.json').write_text(json.dumps(report, indent=2))
    with (args.out / 'predictions.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['run', 'flow_id', 'scenario', 'label', 'lab_score', 'baseline_score'])
        writer.writeheader()
        for s, lab, base in zip(samples, lab_scores, baseline_scores):
            writer.writerow({k: s[k] for k in ['run', 'flow_id', 'scenario', 'label']} | dict(lab_score=lab, baseline_score=base))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    fit = commands.add_parser('train')
    fit.add_argument('--train', type=Path, nargs='+', required=True)
    fit.add_argument('--validation', type=Path, nargs='+', required=True)
    fit.add_argument('--out', type=Path, required=True)
    ev = commands.add_parser('evaluate')
    ev.add_argument('--model', type=Path, required=True)
    ev.add_argument('--runs', type=Path, nargs='+', required=True)
    ev.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    train(args) if args.command == 'train' else evaluate(args)
