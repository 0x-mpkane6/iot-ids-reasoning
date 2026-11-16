"""Verify saved six-model baselines; optionally seal checksums after a successful audit."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from scripts.RandomForest.common import read_json, sha256, write_json
from scripts.ids_models.frozen import verify_frozen
from scripts.ids_models.runtime import load_bundle

CONFIGS = {'RandomForest': 'rf', 'DecisionTree': 'dt', 'KNN': 'knn', 'CNN': 'cnn', 'LSTM': 'lstm', 'CNN_LSTM': 'cnn_lstm'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', action='store_true', help='Seal all six models after verifying existing DT/KNN lock and all results')
    args = parser.parse_args()
    lock_path = ROOT / 'configs/baselines.lock.json'
    lock = read_json(lock_path)
    # Never silently re-seal changes to models already accepted.
    for name, entry in lock['models'].items():
        if entry.get('frozen'):
            verify_frozen(name)
    config = read_json(ROOT / 'configs/iotid20.json')
    labels = config['classes']
    assert not set(config['features']) & {'row_id', 'Flow_ID', 'Src_IP', 'Dst_IP', 'Timestamp', 'Label', 'Cat', 'Sub_Cat'}
    frames, hashes = {}, {}
    for split in ('train', 'validation', 'test'):
        path = ROOT / config['output_dir'] / f'{split}.csv'
        frames[split] = pd.read_csv(path, dtype={c: 'float32' for c in config['features']})
        hashes[split] = sha256(path)
        assert frames[split].row_id.is_unique
        assert np.isfinite(frames[split][config['features']].to_numpy()).all()
    groups = {s: set(pd.util.hash_pandas_object(f[config['features']], index=False).tolist()) for s, f in frames.items()}
    for a, b in [('train', 'validation'), ('train', 'test'), ('validation', 'test')]:
        assert not set(frames[a].row_id) & set(frames[b].row_id), f'Row overlap {a}/{b}'
        assert not groups[a] & groups[b], f'Feature group overlap {a}/{b}'
    report = {'created_utc': datetime.now(timezone.utc).isoformat(), 'status': 'passed',
              'feature_group_representation': 'Original 79 numeric features cast to float32, before model preprocessing.',
              'assessment': 'Artifact/data consistency passed; accepted project baselines, not optimal models. Neural models still have weak MITM F1 and train-validation gaps.',
              'feature_count': len(config['features']), 'dataset': {}, 'models': {},
              'limitations': ['Same fixed split as previous baselines; test has been inspected in earlier project development.',
                             'Neural sequence positions are feature columns, not temporal flow windows.',
                             'Configurations are project choices, not verified exact ThinkFast hyperparameters.',
                             'Training ran concurrently; wall times are not isolated performance benchmarks.',
                             'Feature groups do not overlap across splits; capture/session/device independence is not established.',
                             'Several neural recipe/readout settings changed together; improvements cannot be attributed to one change alone.',
                             'One seed and one split; no claim of statistical significance or optimality.']}
    for split, f in frames.items():
        report['dataset'][split] = {'rows': len(f), 'class_counts': f[config['target']].value_counts().to_dict(), 'sha256': hashes[split], 'unique_feature_groups': len(groups[split])}
    comparisons = []
    for name, stem in CONFIGS.items():
        folder = ROOT / 'models' / name
        path = folder / (name + ('.pt' if name in ('CNN', 'LSTM', 'CNN_LSTM') else '.joblib'))
        training = read_json(folder / 'training.json')
        parameters = read_json(ROOT / 'configs' / f'{stem}.json')
        for key, value in parameters.items():
            assert training['parameters'][key] == value, (name, key)
        assert training['features'] == config['features']
        assert training['train_csv_sha256'] == hashes['train']
        assert training['model_sha256'] == sha256(path)
        bundle = load_bundle(path)
        row = {'model_sha256': sha256(path), 'parameters': parameters, 'splits': {}}
        archive = folder / 'previous_v1'
        if archive.exists():
            old_training = read_json(archive / 'training.json')
            assert sha256(archive / path.name) == old_training['model_sha256']
            for key, value in read_json(archive / 'config.json').items():
                assert old_training['parameters'][key] == value
            row['archive'] = {'path': str(archive.relative_to(ROOT)), 'model_sha256': old_training['model_sha256'], 'integrity': 'passed'}
        row['experiments'] = {}
        for candidate in sorted((folder / 'experiments').glob('candidate_*')):
            if (candidate / 'training.json').exists():
                attempt = read_json(candidate / 'training.json')
                row['experiments'][candidate.name] = {
                    'status': 'completed', 'parameters': attempt['parameters'],
                    'best_validation_macro_f1': attempt.get('best_validation_macro_f1'),
                    'best_epoch': attempt.get('best_epoch')}
            elif (candidate / 'status.json').exists():
                row['experiments'][candidate.name] = read_json(candidate / 'status.json')
        if name != 'KNN':
            train_prediction = bundle['model'].predict(frames['train'][config['features']])
            row['train_metrics'] = {
                'accuracy': accuracy_score(frames['train'][config['target']], train_prediction),
                'macro_f1': f1_score(frames['train'][config['target']], train_prediction, labels=labels, average='macro', zero_division=0)}
        else:
            row['train_metrics_note'] = 'Full KNN train re-query omitted; audit verifies saved evaluation and fresh inference on validation/test samples.'
        for split in ('validation', 'test'):
            result = ROOT / 'evaluation' / name / split
            metrics = read_json(result / 'metrics.json')
            predictions = pd.read_csv(result / 'predictions.csv')
            # Column names follow the shared evaluator convention.
            actual_col = 'actual_class'
            predicted_col = 'predicted_class'
            assert len(predictions) == len(frames[split]) == metrics['rows']
            assert np.array_equal(predictions.row_id, frames[split].row_id)
            assert np.array_equal(predictions[actual_col], frames[split][config['target']])
            assert metrics['model_sha256'] == sha256(path)
            assert metrics['evaluation_csv_sha256'] == hashes[split]
            actual, predicted = predictions[actual_col], predictions[predicted_col]
            accuracy = accuracy_score(actual, predicted)
            macro = f1_score(actual, predicted, labels=labels, average='macro', zero_division=0)
            np.testing.assert_allclose([accuracy, macro], [metrics['summary']['accuracy'], metrics['summary']['macro_f1']], atol=1e-12)
            matrix = pd.read_csv(result / 'confusion_matrix.csv', index_col=0)
            assert matrix.index.tolist() == labels and matrix.columns.tolist() == labels
            np.testing.assert_array_equal(matrix.values, confusion_matrix(actual, predicted, labels=labels))
            # Re-run raw-input inference, independent from saved prediction tables.
            sample = frames[split].iloc[:128]
            reloaded = bundle['model'].predict(sample[config['features']])
            np.testing.assert_array_equal(reloaded, predicted.iloc[:128].values)
            row['splits'][split] = {'accuracy': accuracy, 'macro_f1': macro, 'per_class': {label: metrics['classification_report'][label] for label in labels}}
            oldpath = folder / 'previous_v1/evaluation' / split / 'metrics.json'
            if oldpath.exists():
                old_result = read_json(oldpath)
                assert old_result['evaluation_csv_sha256'] == hashes[split]
                assert old_result['model_sha256'] == old_training['model_sha256']
                assert old_result['training_metadata']['features'] == config['features']
                assert old_result['training_metadata']['train_csv_sha256'] == hashes['train']
                old = old_result['summary']
                row['splits'][split]['previous_accuracy'] = old['accuracy']
                row['splits'][split]['previous_macro_f1'] = old['macro_f1']
                if split == 'validation':
                    assert macro > old['macro_f1'], f'{name}: validation macro-F1 did not improve'
            comparisons.append({'model': name, 'split': split, 'accuracy': accuracy, 'macro_f1': macro, 'previous_accuracy': row['splits'][split].get('previous_accuracy'), 'previous_macro_f1': row['splits'][split].get('previous_macro_f1')})
        if 'history' in training:
            assert abs(training['best_validation_macro_f1'] - row['splits']['validation']['macro_f1']) < 1e-12
            row.update(best_epoch=training['best_epoch'], epochs_completed=training['epochs_completed'])
        weakest = min(labels, key=lambda label: row['splits']['test']['per_class'][label]['f1-score'])
        row['observations'] = {'weakest_test_class': weakest,
                               'weakest_test_class_f1': row['splits']['test']['per_class'][weakest]['f1-score']}
        if 'train_metrics' in row:
            row['observations']['train_validation_macro_f1_gap'] = row['train_metrics']['macro_f1'] - row['splits']['validation']['macro_f1']
        report['models'][name] = row
        if args.seal and name not in ('DecisionTree', 'KNN'):
            files = [ROOT / 'configs' / f'{stem}.json', path, folder / 'training.json']
            if (folder / 'history.csv').exists():
                files.append(folder / 'history.csv')
            files += [p for p in (ROOT / 'evaluation' / name).rglob('*') if p.suffix in {'.json', '.csv'}]
            lock['models'][name] = {'frozen': True, 'feature_count': len(config['features']), 'parameters': parameters,
                                    'files': {str(p.relative_to(ROOT)): sha256(p) for p in sorted(files) if p.is_file()},
                                    'metrics': {s: {k: row['splits'][s][k] for k in ('accuracy', 'macro_f1')} for s in ('validation', 'test')}}
        print(name, row['splits']['test']['accuracy'], row['splits']['test']['macro_f1'], flush=True)
    write_json(ROOT / 'reports/retraining_audit.json', report)
    pd.DataFrame(comparisons).to_csv(ROOT / 'reports/retraining_comparison.csv', index=False)
    if args.seal:
        lock['purpose'] = 'Accepted six-model IDS baselines; fixed data/config/model/evaluation checksums and overwrite protection.'
        write_json(lock_path, lock)
        for name in CONFIGS:
            verify_frozen(name)
    print('Audit passed; ' + ('all six models sealed.' if args.seal else 'manifest unchanged.'))


if __name__ == '__main__':
    main()
