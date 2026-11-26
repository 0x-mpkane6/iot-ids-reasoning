"""Reproducible IoTID20 demo: real RF inference, explicitly simulated LLM."""
import csv
import hashlib
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from reasoning.config import Config
from reasoning.detector import MLBasedIDS
from reasoning.integrations import iotid20
from reasoning.llm_client import MockLLM
from reasoning.pipeline import SemanticIDSPipeline


def main():
    out = ROOT / 'reports' / 'reasoning' / 'offline_walkthrough'
    out.mkdir(parents=True, exist_ok=True)
    path = ROOT / iotid20.MODEL_BUNDLES['RandomForest']
    bundle = iotid20.load_bundle(path)
    model, features = bundle['model'], bundle['features']
    if list(model.feature_names_in_) != list(features):
        raise ValueError('Bundle feature order differs from the trained model')
    source = iotid20.ensure_test_csv(ROOT / 'dataset/processed/iotid20')
    rows = iotid20.read_rows(source, features, limit=1_000_000)
    x = np.asarray([r[0] for r in rows], dtype=np.float32)
    truth = np.asarray([r[1] for r in rows])
    classes = list(model.classes_)
    start = time.perf_counter()
    probabilities = model.predict_proba(x)
    batch_seconds = time.perf_counter() - start
    predictions = np.asarray(classes)[probabilities.argmax(axis=1)]
    scores = 1 - probabilities[:, classes.index('Normal')]
    config = Config.from_dict(json.loads((ROOT / 'configs/reasoning.json').read_text(encoding='utf-8')))
    pipe = SemanticIDSPipeline(
        detector=MLBasedIDS(model, benign_label='Normal'),
        normalizer=iotid20.identity_normalizer(len(features)),
        llm=MockLLM(), config=config, context_resolver=iotid20.describe,
    )
    # Choose by ground-truth class and original order, never by success.
    selected = [(int(np.flatnonzero(truth == label)[0]), 'first row of true class')
                for label in ['Normal', 'DoS', 'Scan', 'Mirai', 'MITM ARP Spoofing']]
    errors = np.flatnonzero(truth != predictions)
    if len(errors):
        selected.append((int(errors[0]), 'first misclassification'))
    examples = []
    for index, reason in selected:
        vector, label, row_id = rows[index]
        result = pipe.process(vector)
        assert result.detection.label == predictions[index]
        assert np.isclose(result.detection.anomaly_score, scores[index])
        examples.append(dict(row_id=row_id, selection=reason, true_label=label,
                             features=dict(zip(features, map(float, vector))),
                             result=asdict(result)))
        print(f'{reason}: row={row_id} true={label} predicted={result.detection.label} '
              f'attack_score={result.detection.anomaly_score:.4f} '
              f'MockLLM_called={result.triggered}')
    report = dict(
        source='IoTID20 test CSV; NOT live ESP32 traffic',
        llm='MockLLM: deterministic simulation; no real LLM API called',
        mitigation='In-memory proposals only; no firewall or device action',
        model_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        rows=len(rows), features=len(features), classes=classes,
        alert_threshold=config.constraints.tau_alert,
        accuracy=accuracy_score(truth, predictions),
        correct=int(np.sum(truth == predictions)), incorrect=len(errors),
        alerts=int(np.sum(scores >= config.constraints.tau_alert)),
        batch_inference_seconds=batch_seconds,
        classification_report=classification_report(truth, predictions, output_dict=True, zero_division=0),
        confusion_matrix=confusion_matrix(truth, predictions, labels=classes).tolist(),
        examples=examples,
    )
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    with (out / 'predictions.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['row_id', 'true_label', 'prediction', 'attack_score', 'alert'])
        for row, prediction, score in zip(rows, predictions, scores):
            writer.writerow([row[2], row[1], prediction, float(score), bool(score >= config.constraints.tau_alert)])
    print(f'Full test: {report["correct"]}/{len(rows)} correct; accuracy={report["accuracy"]:.6f}')
    print(f'Macro-F1={report["classification_report"]["macro avg"]["f1-score"]:.6f}; errors={len(errors)}')
    print(f'Results: {out}')


if __name__ == '__main__':
    main()
