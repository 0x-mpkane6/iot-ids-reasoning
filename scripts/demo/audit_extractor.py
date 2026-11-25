"""Probe cicflowmeter 0.5.0; candidate CSV is NOT approved for RF inference.

Run using .venv-flow/Scripts/python.exe. Process packets synchronously to
avoid the package CLI positional-argument bug and wall-clock GC on old PCAPs.
No feature formulas are modified and no missing fields are zero-filled.
"""
import csv
import hashlib
import importlib.metadata
import json
import re
import subprocess
from pathlib import Path
from scapy.all import PcapReader
from cicflowmeter.flow_session import FlowSession
import cicflowmeter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'reports/esp32/extractor_audit'
PCAP = ROOT / 'reports/esp32/benign_20261121T120541Z/traffic.pcapng'


def normalized(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if importlib.metadata.version('cicflowmeter') != '0.5.0':
        raise RuntimeError('Audit requires exactly cicflowmeter 0.5.0')
    candidate = OUT / 'candidate_flows.csv'
    session = FlowSession(output_mode='csv', output=str(candidate))
    with PcapReader(str(PCAP)) as reader:
        for packet in reader:
            session.process(packet)
    session.flush_flows()
    with candidate.open() as handle:
        flows = list(csv.DictReader(handle))
    features = json.loads((ROOT / 'configs/iotid20.json').read_text())['features']
    lookup = {normalized(k): k for k in flows[0]}
    mapping = []
    for feature in features:
        column = lookup.get(normalized(feature))
        mapping.append(dict(model_feature=feature, candidate_column=column,
                            status='name_match_only_semantics_unverified' if column else 'missing_exact_name'))
    (OUT / 'feature_mapping.json').write_text(json.dumps(mapping, indent=2), encoding='utf-8')

    # Independent packet-level evidence from tshark, keyed by client TCP port.
    fields = ['tcp.srcport', 'tcp.dstport', 'tcp.len', 'frame.len', 'tcp.hdr_len', 'frame.time_epoch']
    command = ['C:/Program Files/Wireshark/tshark.exe', '-r', str(PCAP), '-Y', 'tcp', '-T', 'fields']
    for field in fields:
        command.extend(['-e', field])
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    streams = {}
    for line in output.splitlines():
        src, dst, payload, frame, header, timestamp = line.split('\t')
        port = src if dst == '80' else dst
        entry = streams.setdefault(port, dict(fwd_payload=0, fwd_frame=0, fwd_tcp_header=0,
                                               fwd_packets=0, bwd_packets=0, times=[]))
        entry['times'].append(float(timestamp))
        if dst == '80':
            entry['fwd_payload'] += int(payload)
            entry['fwd_frame'] += int(frame)
            entry['fwd_tcp_header'] += int(header)
            entry['fwd_packets'] += 1
        else:
            entry['bwd_packets'] += 1
    comparisons = []
    for flow in flows:
        observed = streams[str(flow['src_port'])]
        comparisons.append(dict(
            client_port=flow['src_port'],
            candidate_fwd_bytes=float(flow['totlen_fwd_pkts']),
            tcp_payload_bytes=observed['fwd_payload'],
            frame_bytes=observed['fwd_frame'],
            candidate_fwd_header=float(flow['fwd_header_len']),
            tcp_header_bytes=observed['fwd_tcp_header'],
            candidate_fwd_packets=int(flow['tot_fwd_pkts']),
            observed_fwd_packets=observed['fwd_packets'],
            candidate_bwd_packets=int(flow['tot_bwd_pkts']),
            observed_bwd_packets=observed['bwd_packets'],
            candidate_duration=float(flow['flow_duration']),
            observed_duration_seconds=max(observed['times'])-min(observed['times']),
            packet_counts_match=(int(flow['tot_fwd_pkts']) == observed['fwd_packets']
                                 and int(flow['tot_bwd_pkts']) == observed['bwd_packets']),
        ))
    package = Path(cicflowmeter.__file__).parent
    report = dict(
        decision='REJECT_FOR_BASELINE_INFERENCE',
        reason='Known formula differences versus Java upstream; original IoTID20 extractor build not established.',
        candidate_version=importlib.metadata.version('cicflowmeter'),
        pcap_sha256=hashlib.sha256(PCAP.read_bytes()).hexdigest(),
        candidate_flows=len(flows), model_features=len(features),
        name_matches=sum(r['candidate_column'] is not None for r in mapping),
        missing_names=[r['model_feature'] for r in mapping if r['candidate_column'] is None],
        candidate_packet_total=sum(int(f['tot_fwd_pkts']) + int(f['tot_bwd_pkts']) for f in flows),
        observed_packet_total=sum(s['fwd_packets'] + s['bwd_packets'] for s in streams.values()),
        packet_count_mismatch_flows=sum(not c['packet_counts_match'] for c in comparisons),
        source_hashes={str(p.relative_to(package)):hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted(package.rglob('*.py'))},
        comparisons=comparisons,
        inference_performed=False,
    )
    (OUT / 'audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_hashes','comparisons')}, indent=2))
    print('First flow:', json.dumps(comparisons[0]))
    # Regression evidence for the rejected candidate, not acceptance criteria.
    assert len(comparisons) == 20
    assert report['observed_packet_total'] == 206
    assert report['candidate_packet_total'] == 226
    assert report['packet_count_mismatch_flows'] == 20
    assert any(r['candidate_fwd_bytes'] != r['tcp_payload_bytes'] for r in comparisons)


if __name__ == '__main__':
    main()
