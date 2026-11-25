"""Capture bounded benign HTTP traffic to our ESP32; does not run ML."""
import argparse
import csv
import hashlib
import io
import json
import statistics
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interface', required=True, help='dumpcap interface ID or name')
    args = parser.parse_args()
    wireshark = Path('C:/Program Files/Wireshark')
    out = ROOT / 'reports/esp32' / datetime.now(timezone.utc).strftime('benign_%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    pcap = out / 'traffic.pcapng'
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    requests = []
    with (out / 'capture.log').open('w', encoding='utf-8') as log:
        capture = subprocess.Popen([str(wireshark / 'dumpcap.exe'), '-i', args.interface,
                                    '-f', 'host 192.168.4.1 and tcp port 80',
                                    '-a', 'duration:28', '-w', str(pcap)],
                                   stdout=log, stderr=log)
        try:
            time.sleep(2)
            if capture.poll() is not None:
                raise RuntimeError('Capture exited early; inspect capture.log')
            for index in range(20):
                start = time.perf_counter()
                record = dict(index=index, timestamp_utc=datetime.now(timezone.utc).isoformat())
                try:
                    req = urllib.request.Request('http://192.168.4.1/telemetry', headers={'Connection': 'close'})
                    with opener.open(req, timeout=3) as response:
                        record.update(status=response.status, telemetry=json.loads(response.read()))
                except Exception as exc:
                    record['error'] = str(exc)
                record['latency_ms'] = (time.perf_counter() - start) * 1000
                requests.append(record)
                time.sleep(max(0, 1 - (time.perf_counter() - start)))
        finally:
            capture.wait(timeout=35)
            (out / 'requests.json').write_text(json.dumps(requests, indent=2), encoding='utf-8')
    if capture.returncode:
        raise RuntimeError('dumpcap failed; inspect capture.log')
    fields = ['frame.number', 'frame.time_epoch', 'ip.src', 'ip.dst', 'tcp.srcport',
              'tcp.dstport', 'tcp.stream', 'tcp.len', 'tcp.flags', 'http.request.method',
              'http.request.uri', 'http.response.code']
    command = [str(wireshark / 'tshark.exe'), '-r', str(pcap), '-Y', 'ip && tcp', '-T', 'fields', '-E', 'header=y']
    for field in fields:
        command += ['-e', field]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    (out / 'packets.tsv').write_text(result.stdout, encoding='utf-8')
    packets = list(csv.DictReader(io.StringIO(result.stdout), delimiter='\t'))
    good = [r for r in requests if r.get('status') == 200]
    summary = dict(
        scenario='benign: 20 sequential GET /telemetry, target 1 request/second; no attack',
        source='Real PC-to-ESP32 Wi-Fi traffic; not IoTID20 replay',
        capture_filter='host 192.168.4.1 and tcp port 80',
        requests_attempted=len(requests), http_200=len(good),
        latency_ms_mean=statistics.mean(r['latency_ms'] for r in good) if good else None,
        latency_ms_max=max((r['latency_ms'] for r in good), default=None),
        packets=len(packets), pc_to_esp32=sum(p['ip.dst'] == '192.168.4.1' for p in packets),
        esp32_to_pc=sum(p['ip.src'] == '192.168.4.1' for p in packets),
        tcp_streams=len({p['tcp.stream'] for p in packets}),
        captured_http_get=sum(p['http.request.method'] == 'GET' for p in packets),
        captured_http_200=sum(p['http.response.code'] == '200' for p in packets),
        pcap_sha256=hashlib.sha256(pcap.read_bytes()).hexdigest(),
        first_telemetry=good[0]['telemetry'] if good else None,
        last_telemetry=good[-1]['telemetry'] if good else None,
        limitation='Packet/stream counts are diagnostics, NOT a compatible 79-feature ML vector. No live ML inference or false-positive rate measured. Other HTTP clients may appear in capture.',
    )
    (out / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    print(out)


if __name__ == '__main__':
    main()
