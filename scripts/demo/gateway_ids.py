"""Real ESP32 -> TCP capture -> measured flow/context features -> RF -> alerts.

Experimental extractor contract; baseline equivalence is NOT established.
No synthetic features or forced predictions. Optional asynchronous LLM advice.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import importlib.metadata
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import warnings

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from reasoning.detector import MLBasedIDS
from reasoning.integrations.iotid20 import load_bundle
from scripts.demo.flow_features import FIELDS, VERSION, Packet, extract
from scripts.demo import lab_context, lab_context_v2
from scripts.demo.flow_lifecycle import ready_to_emit


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interface', help='Wireshark interface ID; required for live run')
    parser.add_argument('--gateway-ip', default='192.168.4.2')
    parser.add_argument('--serial-port', default='COM3')
    parser.add_argument('--scenarios', nargs='+', choices=['normal', 'burst', 'scan', 'unavailable', 'multiservice', 'healthcheck', 'openscan', 'slow_scan'],
                        default=['normal', 'burst', 'scan'])
    parser.add_argument('--context-version', choices=['v1', 'v2'])
    parser.add_argument('--slow-gap-ms', type=int, default=3500)
    parser.add_argument('--scenario-gap-seconds', type=float, default=11)
    parser.add_argument('--close-grace-ms', type=int, default=250)
    parser.add_argument('--model', type=Path, default=ROOT / 'models/RandomForest/RandomForest.joblib')
    parser.add_argument('--normal-gap-ms', type=int, default=1000)
    parser.add_argument('--burst-gap-ms', type=int, default=50)
    parser.add_argument('--probe-gap-ms', type=int, default=50)
    parser.add_argument('--scan-offset', type=int, default=0)
    parser.add_argument('--capture-seconds', type=float, help='Optional bounded capture duration; fails if scenarios are incomplete')
    parser.add_argument('--count', type=int, default=12)
    parser.add_argument('--pcap', type=Path, help='Re-extract an existing capture; no device commands')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--llm', action='store_true', help='Explain RF alerts with real Gemini API')
    parser.add_argument('--llm-model', default='gemini-3.5-flash-lite')
    parser.add_argument('--llm-max-calls', type=int, default=6)
    parser.add_argument('--wireshark', type=Path, default=Path('C:/Program Files/Wireshark'))
    args = parser.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if not 1 <= args.llm_max_calls <= 20:
        parser.error('--llm-max-calls must be 1..20')
    if args.llm and args.pcap:
        parser.error('LLM demo requires live capture; omit --llm for PCAP verification')
    if not 1 <= args.count <= 100:
        parser.error('--count must be 1..100')
    if any(not 20 <= gap <= 10000 for gap in [args.normal_gap_ms, args.burst_gap_ms, args.probe_gap_ms, args.slow_gap_ms]):
        parser.error('traffic gaps must be 20..10000 ms')
    if not 0 <= args.scenario_gap_seconds <= 60 or not 100 <= args.close_grace_ms <= 2000:
        parser.error('scenario gap must be 0..60 seconds and close grace 100..2000 ms')
    if not 0 <= args.scan_offset < 20:
        parser.error('--scan-offset must be 0..19')
    if args.capture_seconds is not None and not 5 <= args.capture_seconds <= 3600:
        parser.error('--capture-seconds must be 5..3600')
    if not args.pcap and not args.interface:
        parser.error('--interface is required for live capture')
    address = ipaddress.IPv4Address(args.gateway_ip)
    if address not in ipaddress.IPv4Network('192.168.4.0/24') or address.packed[-1] in (0, 1, 255):
        parser.error('gateway must be a host on the isolated ESP32 AP subnet')
    out = args.out or ROOT / 'reports/esp32' / datetime.now(timezone.utc).strftime('gateway_%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    model_path = args.model.resolve()
    bundle = load_bundle(model_path)
    detector = MLBasedIDS(bundle['model'], benign_label='Normal')
    features = list(bundle['features'])
    if hasattr(bundle['model'], 'feature_names_in_') and list(bundle['model'].feature_names_in_) != features:
        raise ValueError('Bundle feature order differs from fitted model')
    contract = bundle.get('lab_contract')
    model_context = lab_context_v2 if contract and contract['version'] == lab_context_v2.VERSION else lab_context
    selected_context = (lab_context_v2 if args.context_version == 'v2' else lab_context) if args.context_version else model_context
    if model_context is lab_context_v2 and selected_context is not lab_context_v2:
        raise ValueError('v2 model requires v2 context')
    measured_features = json.loads((ROOT / 'configs/iotid20.json').read_text())['features'] + selected_context.CONTEXT_FEATURES
    if not set(features).issubset(measured_features):
        raise ValueError('Model requests unsupported features')
    if contract:
        if contract['extractor_sha256'] != digest(ROOT / 'scripts/demo/flow_features.py') or contract['context_sha256'] != digest(model_context.__file__):
            raise ValueError('Lab model extractor contract changed; refuse mismatched inference')
        if contract.get('legacy_context_sha256', digest(lab_context.__file__)) != digest(lab_context.__file__):
            raise ValueError('Legacy context dependency changed')
        if contract.get('close_grace_ms', args.close_grace_ms) != args.close_grace_ms:
            raise ValueError('Flow close policy differs from trained model')
        if contract.get('lifecycle_sha256', digest(ROOT / 'scripts/demo/flow_lifecycle.py')) != digest(ROOT / 'scripts/demo/flow_lifecycle.py'):
            raise ValueError('Flow lifecycle implementation changed')
        if features != contract['features']:
            raise ValueError('Lab model feature contract mismatch')
    context = selected_context.ConnectionContext()
    context_snapshots = {}
    last_received = {}
    threshold = json.loads((ROOT / 'configs/reasoning.json').read_text())['constraints']['tau_alert']
    if contract and bundle.get('threshold') != threshold:
        raise ValueError('Configured alert threshold differs from frozen lab model')
    flows, predictions, requests, serial_lines, scenario_times = {}, [], [], [], []
    capture = server = serial_port = None
    servers = []
    stop = threading.Event()
    commands_error = []
    commands_done = threading.Event()
    command_thread = None
    packet_count = 0
    packet_frames = set()
    flow_index = 0
    reasoner = None
    start = time.time()
    pcap = args.pcap.resolve() if args.pcap else out / 'traffic.pcapng'
    capture_filter = f'host 192.168.4.1 and host {args.gateway_ip} and tcp portrange 18080-18104'
    command = [str(args.wireshark / 'tshark.exe'), '-n', '-l']
    if args.pcap:
        command += ['-r', str(pcap), '-Y', 'ip && tcp']
    else:
        gaps_ms = {'normal': args.normal_gap_ms, 'burst': args.burst_gap_ms,
                   'scan': args.probe_gap_ms, 'unavailable': args.probe_gap_ms,
                   'multiservice': args.burst_gap_ms, 'healthcheck': args.probe_gap_ms,
                   'openscan': args.probe_gap_ms, 'slow_scan': args.slow_gap_ms}
        duration = args.capture_seconds or 8 + sum(args.scenario_gap_seconds + 1 + args.count * (
            (1.5 if s in ('normal', 'burst', 'multiservice') else .36) + gaps_ms[s] / 1000) for s in args.scenarios)
        command += ['-i', args.interface, '-f', capture_filter, '-w', str(pcap), '-P',
                    '-a', f'duration:{duration}']
    command += ['-T', 'fields', '-E', 'occurrence=f']
    for field in FIELDS:
        command += ['-e', field]

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def do_POST(self):
            self.connection.settimeout(2)
            length = int(self.headers.get('Content-Length', '0'))
            if self.path != '/telemetry' or not 0 < length <= 4096:
                self.send_error(400)
                return
            body = json.loads(self.rfile.read(length))
            requests.append(dict(received_at=time.time(), peer=list(self.client_address),
                                 local_port=self.server.server_port, body=body))
            payload = b'{"ok":true}'
            self.send_response(200)
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(payload)
            self.close_connection = True

        def log_message(self, *unused):
            pass

    def send_commands():
        try:
            # Allow capture to initialize before generating any traffic.
            if stop.wait(3):
                return
            for scenario in args.scenarios:
                scenario_times.append(dict(scenario=scenario, start=time.time()))
                serial_port.write(f'RUN {args.gateway_ip} {scenario} {args.count} {gaps_ms[scenario]} {args.scan_offset}\n'.encode())
                deadline = time.monotonic() + args.count * (2 + gaps_ms[scenario] / 1000) + 15
                done = False
                while time.monotonic() < deadline and not stop.is_set():
                    line = serial_port.readline().decode('utf-8', errors='replace').strip()
                    if line:
                        serial_lines.append(dict(time=time.time(), line=line))
                        print('ESP32:', line, flush=True)
                    if line == f'DONE {scenario}':
                        done = True
                        break
                if not done:
                    raise RuntimeError(f'ESP32 did not complete {scenario}; inspect serial.json')
                scenario_times[-1]['end'] = time.time()
                if stop.wait(args.scenario_gap_seconds):
                    return
        except Exception as exc:
            commands_error.append(str(exc))
        finally:
            commands_done.set()
            stop.set()

    def emit(stream, packets, reason, feature_file, prediction_file, alert_file):
        nonlocal flow_index
        measured = extract(packets)
        measured.update(context_snapshots[stream])
        if set(measured) != set(measured_features):
            raise ValueError(f'Feature schema mismatch: {set(measured_features) ^ set(measured)}')
        vector = np.asarray([measured[f] for f in features], dtype=np.float32)
        if not np.isfinite(vector).all():
            raise ValueError('Non-finite extracted feature; refusing inference')
        flow_index += 1
        flow_id = f'tcp-{stream}-{flow_index}'
        feature_file.writerow({'flow_id': flow_id, **measured})
        before = time.perf_counter()
        with warnings.catch_warnings():
            # Order is checked against feature_names_in_ above; detector accepts arrays.
            warnings.filterwarnings('ignore', message='X does not have valid feature names', category=UserWarning)
            detection = detector.detect(vector)
        inference_ms = (time.perf_counter() - before) * 1000
        first, last = packets[0], packets[-1]
        scenario = next((s['scenario'] for s in scenario_times
                         if s['start'] <= first.time / 1e6 <= s.get('end', time.time())), 'unknown')
        record = dict(flow_id=flow_id, stream=stream, src=first.src, dst=first.dst,
                      src_port=first.sport, dst_port=first.dport, scenario=scenario,
                      first_frame=first.frame, last_frame=last.frame,
                      frames=[p.frame for p in packets], packets=len(packets),
                      first_packet_epoch=first.time / 1e6, last_packet_epoch=last.time / 1e6,
                      closed_by=reason, extractor=VERSION,
                      context_extractor=selected_context.VERSION,
                      model_name=bundle.get('name', 'IoTID20 baseline RF'),
                      model_contract='matched_lab_training' if contract else 'unverified_IoTID20',
                      extractor_baseline_equivalence='unverified',
                      **asdict(detection), threshold=threshold,
                      triggered=detection.anomaly_score >= threshold, inference_ms=inference_ms,
                      emitted_epoch=time.time(),
                      live_from_first_packet_ms=(time.time() - first.time / 1e6) * 1000 if not args.pcap else None,
                      feature_sha256=hashlib.sha256(vector.tobytes()).hexdigest())
        predictions.append(record)
        prediction_file.write(json.dumps(record) + '\n')
        prediction_file.flush()
        if record['triggered']:
            alert_file.write(json.dumps(dict(type='rf_intrusion_alert', **record)) + '\n')
            alert_file.flush()
        print(f"{'ALERT' if record['triggered'] else 'NO_ALERT'} {flow_id} {scenario} "
              f"{first.src}:{first.sport} -> {first.dst}:{first.dport} "
              f"RF={detection.label} score={detection.anomaly_score:.4f}", flush=True)
        if reasoner is not None:
            reasoner.submit(record, measured)

    events = queue.Queue()
    def read_capture():
        for line in capture.stdout:
            events.put(line)
        events.put(None)

    try:
        if args.llm:
            if selected_context is not lab_context_v2 or not contract:
                raise ValueError('LLM demo requires RF lab v2')
            from scripts.demo.live_llm import AlertReasoner
            reasoner = AlertReasoner(out, model=args.llm_model, max_calls=args.llm_max_calls)
            print(f'LLM enabled: {args.llm_model}; max {args.llm_max_calls} calls; advice only', flush=True)
        if not args.pcap:
            import serial
            for port in [18080, 18101, 18102, 18103, 18104]:
                server = ThreadingHTTPServer((args.gateway_ip, port), Handler)
                servers.append(server)
                threading.Thread(target=server.serve_forever, daemon=True).start()
            serial_port = serial.Serial()
            serial_port.port = args.serial_port
            serial_port.baudrate = 115200
            serial_port.timeout = 0.3
            serial_port.dtr = False
            serial_port.rts = False
            serial_port.open()
            serial_port.reset_input_buffer()
        with (out / 'capture.log').open('w') as log, \
             (out / 'packets.tsv').open('w', newline='') as raw, \
             (out / 'features.csv').open('w', newline='') as fc, \
             (out / 'predictions.jsonl').open('w') as pf, \
             (out / 'alerts.jsonl').open('w') as af:
            raw.write('\t'.join(FIELDS) + '\n')
            writer = csv.DictWriter(fc, fieldnames=['flow_id'] + measured_features)
            writer.writeheader()
            capture = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log, text=True,
                                       bufsize=1)
            threading.Thread(target=read_capture, daemon=True).start()
            if not args.pcap:
                command_thread = threading.Thread(target=send_commands, daemon=True)
                command_thread.start()
            while True:
                try:
                    line = events.get(timeout=0.1)
                except queue.Empty:
                    line = ''
                if line is None:
                    break
                if line:
                    raw.write(line)
                    packet = Packet.parse(line)
                    if packet.frame in packet_frames:
                        raise ValueError('Duplicate captured frame')
                    packet_frames.add(packet.frame)
                    packet_count += 1
                    group = flows.setdefault(packet.stream, [])
                    if group and packet.time - group[0].time >= 120000000:
                        emit(packet.stream, flows.pop(packet.stream), '120s_timeout', writer, pf, af)
                        group = flows.setdefault(packet.stream, [])
                    context_snapshots[packet.stream] = context.observe(packet)
                    group.append(packet)
                    last_received[packet.stream] = time.monotonic()
                if not args.pcap and not line:
                    for stream, group in list(flows.items()):
                        reset = any(p.flags & 4 for p in group)
                        fin_endpoints = {(p.src, p.sport) for p in group if p.flags & 1}
                        terminal = reset or len(fin_endpoints) == 2
                        if ready_to_emit(group, last_received[stream], time.monotonic(),
                                         args.close_grace_ms / 1000, backlog_empty=events.empty()):
                            emit(stream, flows.pop(stream), f'tcp_closed_{args.close_grace_ms}ms' if terminal else '2s_idle', writer, pf, af)
                            fc.flush()
            for stream, group in flows.items():
                emit(stream, group, 'capture_end', writer, pf, af)
            capture.wait(timeout=10)
            if capture.returncode:
                raise RuntimeError('tshark failed; inspect capture.log')
        if commands_error:
            raise RuntimeError('; '.join(commands_error))
        if not args.pcap and not commands_done.is_set():
            raise RuntimeError('Capture ended before ESP32 scenarios completed')
        if not predictions:
            raise RuntimeError('No TCP flows captured; check Wi-Fi and firewall')
        assert sum(p['packets'] for p in predictions) == packet_count
        if reasoner is not None:
            print('Waiting for queued LLM explanations (RF capture has finished)...', flush=True)
            reasoner.close()
        summary = dict(source='pcap_reextraction' if args.pcap else 'real_esp32_wifi',
                       extractor=VERSION, baseline_equivalence='unverified',
                       model_sha256=digest(model_path), pcap_sha256=digest(pcap),
                       model_path=str(model_path.relative_to(ROOT)) if model_path.is_relative_to(ROOT) else str(model_path),
                       model_name=bundle.get('name', 'IoTID20 baseline RF'),
                       model_contract='matched_lab_training' if contract else 'unverified_IoTID20',
                       context_sha256=digest(selected_context.__file__), context_version=selected_context.VERSION,
                       legacy_context_sha256=digest(lab_context.__file__), close_grace_ms=args.close_grace_ms,
                       flow_lifecycle='receipt_clock_drain_v1', lifecycle_sha256=digest(ROOT / 'scripts/demo/flow_lifecycle.py'),
                       extractor_sha256=digest(ROOT / 'scripts/demo/flow_features.py'),
                       firmware_sha256=digest(ROOT / 'firmware/esp32_gateway/esp32_gateway.ino'),
                       gateway_sha256=digest(Path(__file__)),
                       versions={name: importlib.metadata.version(name) for name in ['numpy', 'scikit-learn', 'joblib', 'pyserial']},
                       python_version=sys.version,
                       features=len(features), measured_features=len(measured_features), packets=packet_count, flows=len(predictions),
                       alerts=sum(p['triggered'] for p in predictions), threshold=threshold,
                       http_requests=len(requests), elapsed_seconds=time.time() - start,
                       scenarios=scenario_times, by_scenario={})
        summary['expected_http_requests'] = None if args.pcap else args.count * sum(s in ('normal', 'burst', 'multiservice') for s in args.scenarios)
        summary['http_delivery_complete'] = None if args.pcap else len(requests) == summary['expected_http_requests']
        summary['llm'] = reasoner.summary() if reasoner is not None else {'enabled': False}
        summary['inference_ms_mean'] = sum(p['inference_ms'] for p in predictions) / len(predictions)
        summary['live_from_first_packet_ms_mean'] = None if args.pcap else sum(p['live_from_first_packet_ms'] for p in predictions) / len(predictions)
        for scenario in {p['scenario'] for p in predictions}:
            subset = [p for p in predictions if p['scenario'] == scenario]
            summary['by_scenario'][scenario] = dict(
                flows=len(subset), alerts=sum(p['triggered'] for p in subset),
                prediction_counts={label: sum(p['label'] == label for p in subset)
                                   for label in sorted({p['label'] for p in subset})},
                alert_fraction=sum(p['triggered'] for p in subset) / len(subset))
        summary['limitations'] = [
            'lab-tcp-v1 formulas are explicit but not proven equivalent to the IoTID20 extractor.',
            'Normal telemetry alerts are false positives; burst is a bounded load test, not proven DoS.',
            'RF labels are predictions, not proof of Mirai/ARP spoofing or attack success.',
            'PC is the collection endpoint and IDS gateway process; it is not forwarding third-party traffic.',
            'Optional LLM output is advice only; no firewall mitigation or baseline retraining is performed.',
            'The separate lab model, if selected, recognizes Normal versus PortScan only; burst and unavailable are benign lab controls.']
        (out / 'summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary, indent=2), flush=True)
        print(out, flush=True)
        if summary['http_delivery_complete'] is False:
            raise RuntimeError('Not all ESP32 HTTP telemetry reached the gateway; inspect evidence')
    finally:
        stop.set()
        if command_thread:
            command_thread.join(timeout=2)
        if capture and capture.poll() is None:
            capture.terminate()
            capture.wait(timeout=10)
        for server in servers:
            server.shutdown()
            server.server_close()
        if serial_port and serial_port.is_open:
            serial_port.dtr = False
            serial_port.rts = False
            serial_port.close()
        (out / 'serial.json').write_text(json.dumps(serial_lines, indent=2))
        (out / 'requests.json').write_text(json.dumps(requests, indent=2))
        (out / 'scenarios.json').write_text(json.dumps(scenario_times, indent=2))
        if reasoner is not None:
            reasoner.close()


if __name__ == '__main__':
    main()
