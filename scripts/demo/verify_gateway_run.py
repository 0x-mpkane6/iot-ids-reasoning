"""Independently reconcile saved PCAP, feature rows, RF predictions and alerts."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import warnings
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from reasoning.integrations.iotid20 import load_bundle


def verify(run, tshark):
    summary = json.loads((run / 'summary.json').read_text())
    pcap = run / 'traffic.pcapng'
    assert hashlib.sha256(pcap.read_bytes()).hexdigest() == summary['pcap_sha256']
    model = ROOT / summary.get('model_path', 'models/RandomForest/RandomForest.joblib')
    assert hashlib.sha256(model.read_bytes()).hexdigest() == summary['model_sha256']
    fields = ['frame.number', 'ip.src', 'tcp.srcport', 'tcp.len', 'tcp.hdr_len', 'tcp.stream',
              'frame.time_epoch', 'tcp.flags', 'tcp.dstport', 'ip.dst']
    cmd = [str(tshark), '-r', str(pcap), '-Y', 'ip && tcp', '-T', 'fields']
    for field in fields:
        cmd += ['-e', field]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    packets = {}
    for line in result.stdout.splitlines():
        frame, src, port, length, header, stream, timestamp, flags, dport, dst = line.split('\t')
        packets[int(frame)] = dict(src=src, port=int(port), length=int(length), header=int(header), stream=int(stream),
                                   time=int(Decimal(timestamp) * 1000000), flags=int(flags, 16), dport=int(dport), dst=dst)
    # Independent rolling-window calculation from PCAP, before any model output.
    origins, starts, contexts, outcomes = {}, [], {}, {}
    for frame, packet in packets.items():
        stream = packet['stream']
        if stream not in origins:
            origins[stream] = (packet['src'], packet['dport'])
            outcomes[stream] = dict(src=packet['src'], dst=packet['dst'], sport=packet['port'], port=packet['dport'],
                                    time=packet['time'], synack=False, handshake=False,
                                    syn=bool(packet['flags'] & 2 and not packet['flags'] & 16))
            if packet['flags'] & 2 and not packet['flags'] & 16:
                starts.append(packet)
        source, destination_port = origins[stream]
        recent = [r for r in starts if r['src'] == source and 0 <= packet['time'] - r['time'] <= 3000000]
        contexts[frame] = dict(Recent_Connections=len(recent),
                               Recent_Dst_Ports=len({r['dport'] for r in recent}),
                               Recent_Same_Port_Connections=sum(r['dport'] == destination_port for r in recent))
        state = outcomes[stream]
        forward = (packet['src'], packet['port']) == (state['src'], state['sport'])
        if not forward and packet['flags'] & 18 == 18:
            state['synack'] = True
        if forward and state['synack'] and packet['flags'] & 16 and not packet['flags'] & 6:
            state['handshake'] = True
        long = [r for r in outcomes.values() if (r['src'], r['dst']) == (source, state['dst']) and r['syn'] and 0 <= packet['time'] - r['time'] <= 10000000]
        contexts[frame].update(Long_Connections=len(long),
                              Long_Unanswered_Ports=len({r['port'] for r in long if not r['synack']}),
                              Long_Answered_Ports=len({r['port'] for r in long if r['synack']}),
                              Current_SynAck=int(state['synack']), Current_Handshake=int(state['handshake']))
    with (run / 'features.csv').open() as handle:
        rows = {r['flow_id']: r for r in csv.DictReader(handle)}
    predictions = [json.loads(line) for line in (run / 'predictions.jsonl').read_text().splitlines()]
    alerts = [json.loads(line) for line in (run / 'alerts.jsonl').read_text().splitlines()]
    bundle = load_bundle(model)
    assert len(predictions) == summary['flows'] == len(rows)
    if bundle.get('lab_contract'):
        assert summary['threshold'] == bundle['threshold']
    seen = []
    for p in predictions:
        assert p['threshold'] == summary['threshold']
        row = rows[p['flow_id']]
        for name, value in contexts[p['last_frame']].items():
            if name in row:
                assert float(row[name]) == value, (p['flow_id'], name)
        captured = [packets[frame] for frame in p['frames']]
        assert all(c['stream'] == p['stream'] for c in captured)
        fwd = [c for c in captured if (c['src'], c['port']) == (p['src'], p['src_port'])]
        bwd = [c for c in captured if (c['src'], c['port']) != (p['src'], p['src_port'])]
        for name, group in [('Fwd', fwd), ('Bwd', bwd)]:
            assert float(row[f'Tot_{name}_Pkts']) == len(group)
            assert float(row[f'TotLen_{name}_Pkts']) == sum(c['length'] for c in group)
            assert float(row[f'{name}_Header_Len']) == sum(c['header'] for c in group)
        vector = np.array([float(row[f]) for f in bundle['features']], dtype=np.float32)
        assert hashlib.sha256(vector.tobytes()).hexdigest() == p['feature_sha256']
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='X does not have valid feature names')
            probs = bundle['model'].predict_proba(vector.reshape(1, -1))[0]
        expected = dict(zip(map(str, bundle['model'].classes_), map(float, probs)))
        assert all(abs(p['class_probabilities'][k] - v) < 1e-10 for k, v in expected.items())
        assert p['label'] == str(bundle['model'].classes_[np.argmax(probs)])
        assert abs(p['anomaly_score'] - (1 - expected['Normal'])) < 1e-10
        assert p['triggered'] == (p['anomaly_score'] >= p['threshold'])
        seen += p['frames']
    assert len(seen) == len(set(seen)) == len(packets) == summary['packets']
    assert set(seen) == set(packets)
    assert {p['flow_id'] for p in predictions} == set(rows)
    if summary.get('flow_lifecycle') == 'receipt_clock_drain_v1':
        assert len({p['stream'] for p in predictions}) == len(predictions), 'Short lab TCP stream fragmented during inference'
    assert len(alerts) == summary['alerts']
    assert [p['flow_id'] for p in alerts] == [p['flow_id'] for p in predictions if p['triggered']]
    for alert in alerts:
        assert alert['type'] == 'rf_intrusion_alert'
        original = next(p for p in predictions if p['flow_id'] == alert['flow_id'])
        assert {k: v for k, v in alert.items() if k != 'type'} == original
    report = dict(result='PASS', packets=len(packets), flows=len(predictions), alerts=len(alerts),
                  checks=['pcap/model SHA256', 'every frame used exactly once',
                          'directional packet/payload/header totals', 'float32 vector SHA256',
                          'fresh RF probability/label reproduction', 'threshold and alert provenance'],
                  limitation='Does not establish IoTID20 extractor equivalence or detection accuracy.')
    if summary.get('context_sha256'):
        report['checks'].append('causal 3-second context independently recomputed from PCAP')
    if summary.get('context_version') == 'lab-tcp-context-v2':
        report['checks'].append('causal 10-second outcomes independently recomputed from PCAP')
    (run / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--tshark', type=Path, default=Path('C:/Program Files/Wireshark/tshark.exe'))
    args = parser.parse_args()
    verify(args.run, args.tshark)
