"""Report model/domain mismatch without changing data, thresholds or weights."""
import argparse
import collections
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from reasoning.integrations.iotid20 import load_bundle, ensure_test_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    bundle = load_bundle(ROOT / 'models/RandomForest/RandomForest.joblib')
    model, features = bundle['model'], bundle['features']
    with ensure_test_csv(ROOT / 'dataset/processed/iotid20').open() as handle:
        normal = [float(r['Flow_Duration']) for r in csv.DictReader(handle) if r['Cat'] == 'Normal']
    with (args.run / 'features.csv').open() as handle:
        measured = {r['flow_id']: float(r['Flow_Duration']) for r in csv.DictReader(handle)}
    preds = [json.loads(line) for line in (args.run / 'predictions.jsonl').read_text().splitlines()]
    lab_normal = [p for p in preds if p['scenario'] == 'normal']
    roots = collections.Counter((features[t.tree_.feature[0]], float(t.tree_.threshold[0])) for t in model.estimators_)
    report = dict(
        top_feature_importances=sorted([dict(feature=f, importance=float(v)) for f, v in zip(features, model.feature_importances_)], key=lambda r: -r['importance'])[:10],
        root_splits=[dict(feature=f, threshold=t, trees=n) for (f, t), n in roots.most_common()],
        test_normal_duration=dict(count=len(normal), minimum=min(normal), maximum=max(normal)),
        lab_normal_duration_us=[measured[p['flow_id']] for p in lab_normal],
        lab_normal_false_positives=sum(p['triggered'] for p in lab_normal),
        lab_normal_flows=len(lab_normal),
        interpretation='All tree roots split on Flow_Duration near 551. Normal test rows end at 550, while real HTTP connections take milliseconds. This supports severe distribution/extraction mismatch; it does not isolate the original dataset or extractor cause. Do not shorten real durations, change ports, relabel benign traffic, or tune the threshold just to obtain a successful-looking demo.',
        next_step='Recover original PCAP/extractor contract, or train and evaluate a separately named lab model on independent sessions using a fixed extractor; preserve baseline.')
    (args.run / 'model_diagnosis.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
