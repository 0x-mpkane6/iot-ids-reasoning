"""Bounded, asynchronous Gemini explanations of measured RF alerts.

No scenario/ground truth or packet payload is sent. Advice is never executed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import re
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
MODEL = 'gemini-3.5-flash-lite'
BASE_URL = 'https://generativelanguage.googleapis.com/v1beta/openai/'
FIELDS = ('Tot_Fwd_Pkts', 'Tot_Bwd_Pkts', 'SYN_Flag_Cnt', 'ACK_Flag_Cnt',
          'Fwd_Act_Data_Pkts', 'Long_Connections', 'Long_Unanswered_Ports',
          'Long_Answered_Ports', 'Current_SynAck', 'Current_Handshake')
INSTRUCTION = '''You explain IoT IDS alerts using only supplied measured evidence.
RF is a fallible Normal/PortScan lab classifier, not proof of malicious intent.
Long_Connections is the number of initial SYN streams in the last 10 seconds,
NOT connections of long duration. Long_Unanswered_Ports counts distinct ports
without observed SYN-ACK; Long_Answered_Ports counts distinct ports with SYN-ACK
in that same causal window. Current_SynAck and Current_Handshake are indicators
for the current flow. Fwd_Act_Data_Pkts counts forward application-bearing packets.
Write natural Vietnamese with full diacritics. Translate Long_Connections as
'số kết nối trong 10 giây', never 'kết nối kéo dài'.
Consider legitimate retries and
health checks. Do not claim malware, DoS, successful blocking or attack success.
Return one JSON object with assessment (Normal|PortScan|Uncertain), confidence
(number 0..1, self-reported not calibrated), severity (Normal|Warning|Critical),
explanation (short Vietnamese text), evidence (list of Vietnamese strings),
limitations (list of Vietnamese strings), recommendations (list of Vietnamese
strings; advice only, never executed). Each list has at most 3 short items.
Do not invent values or hidden evidence.'''


def read_key(path=ROOT / 'API_key.md'):
    key = os.environ.get('GEMINI_API_KEY')
    if key:
        return key.strip()
    try:
        text = Path(path).read_text(encoding='utf-8-sig')
    except OSError:
        raise ValueError('Missing API_key.md or GEMINI_API_KEY') from None
    keys = set(re.findall(r'(?<![A-Za-z0-9_.-])(?:AIza[A-Za-z0-9_-]{20,}|AQ\.[A-Za-z0-9_.-]{20,})', text))
    if len(keys) != 1:
        raise ValueError('API_key.md must contain exactly one Gemini API key')
    return keys.pop()


def make_client():
    from openai import OpenAI
    # Never inherit the historical third-party endpoint from reasoning.json.
    return OpenAI(api_key=read_key(), base_url=BASE_URL,
                  timeout=30.0, max_retries=0)


def safe_error(exc):
    # Do not serialize exception bodies: providers can echo sensitive input.
    status = getattr(exc, 'status_code', None)
    code = getattr(exc, 'code', None)
    known_code = code if code in ('insufficient_quota', 'rate_limit_exceeded', 'invalid_api_key', 'model_not_found', 'credit_balance_exhausted') else None
    return {'error_type': type(exc).__name__, 'http_status': status, 'error_code': known_code,
            'hint': {401: 'Check API key', 403: 'Check project/model permissions',
                     429: 'Gemini quota/rate limit reached; check AI Studio Free Tier limits',
                     404: 'Check model access'}.get(status, 'Check Internet/API availability or response format')}


def evidence_for(record, measured):
    return {'rf_label': record['label'], 'rf_score': record['anomaly_score'],
            'threshold': record['threshold'], 'context_seconds': 10,
            'features': {k: float(measured[k]) for k in FIELDS if k in measured}}


def explain(client, model, evidence):
    response = client.chat.completions.create(
        model=model, temperature=0, max_tokens=2048,
        response_format={'type': 'json_object'},
        messages=[{'role': 'system', 'content': INSTRUCTION},
                  {'role': 'user', 'content': json.dumps(evidence, allow_nan=False)}])
    if response.choices[0].finish_reason != 'stop':
        raise ValueError('Incomplete model response')
    data = json.loads(response.choices[0].message.content)
    if not isinstance(data, dict):
        raise ValueError('Expected JSON object')
    if data.get('assessment') not in ('Normal', 'PortScan', 'Uncertain'):
        raise ValueError('Invalid assessment')
    confidence = data.get('confidence')
    if isinstance(confidence, bool) or not isinstance(confidence, (float, int)) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError('Invalid confidence')
    if data.get('severity') not in ('Normal', 'Warning', 'Critical') or not isinstance(data.get('explanation'), str):
        raise ValueError('Invalid explanation/severity')
    for field in ('evidence', 'limitations', 'recommendations'):
        if not isinstance(data.get(field), list) or not all(isinstance(x, str) for x in data[field]):
            raise ValueError('Invalid response list')
    return {'response': data, 'response_id': response.id, 'returned_model': response.model,
            'usage': response.usage.model_dump() if response.usage else None}


class AlertReasoner:
    def __init__(self, out, model=MODEL, max_calls=6, cooldown=15, client=None):
        self.client = client if client is not None else make_client()
        self.model, self.max_calls, self.cooldown = model, max_calls, cooldown
        self.queue = queue.Queue(maxsize=3)
        self.last = {}
        self.accepted = self.skipped = self.ok = self.errors = 0
        self.closed = False
        self.lock = threading.Lock()
        self.file = (Path(out) / 'llm_results.jsonl').open('w', encoding='utf-8')
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def _write(self, record):
        with self.lock:
            self.file.write(json.dumps(record, ensure_ascii=False) + '\n')
            self.file.flush()

    def submit(self, record, measured):
        if not record['triggered']:
            return
        now = time.monotonic()
        pair = (record['src'], record['dst'])
        reason = ('call_limit' if self.accepted >= self.max_calls else
                  'cooldown' if now - self.last.get(pair, -float('inf')) < self.cooldown else None)
        item = {'flow_id': record['flow_id'], 'model': self.model,
                'alert_emitted_epoch': record['emitted_epoch'],
                'evidence': evidence_for(record, measured)}
        if reason is None:
            try:
                self.queue.put_nowait(item)
            except queue.Full:
                reason = 'queue_full'
        if reason:
            self.skipped += 1
            self._write({'flow_id': record['flow_id'], 'status': 'skipped', 'reason': reason})
        else:
            self.accepted += 1
            self.last[pair] = now
            print(f"LLM QUEUED {record['flow_id']} model={self.model}", flush=True)

    def _work(self):
        while True:
            item = self.queue.get()
            try:
                if item is None:
                    return
                started = time.time()
                item['started_epoch'] = started
                item['prompt_sha256'] = hashlib.sha256((INSTRUCTION + json.dumps(item['evidence'])).encode()).hexdigest()
                try:
                    item.update(explain(self.client, self.model, item['evidence']))
                    item['status'] = 'ok'
                    self.ok += 1
                    print(f"LLM OK {item['flow_id']}: " + json.dumps(item['response'], ensure_ascii=False), flush=True)
                except Exception as exc:
                    item.update(status='error', **safe_error(exc))
                    self.errors += 1
                    print(f"LLM ERROR {item['flow_id']}: {item['error_type']} - {item['hint']}", flush=True)
                item['finished_epoch'] = time.time()
                item['api_latency_s'] = item['finished_epoch'] - started
                item['alert_to_result_s'] = item['finished_epoch'] - item['alert_emitted_epoch']
                item['mitigation_executed'] = False
                self._write(item)
            finally:
                self.queue.task_done()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.queue.put(None)
        self.thread.join()
        self.file.close()

    def summary(self):
        return dict(model=self.model, submitted=self.accepted, successful=self.ok,
                    errors=self.errors, skipped=self.skipped, max_calls=self.max_calls,
                    cooldown_seconds=self.cooldown, mitigation_executed=False)


def main():
    import sys
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description='One real Gemini API smoke test, no ESP32 needed; uses project quota.')
    parser.add_argument('--model', default=MODEL)
    args = parser.parse_args()
    try:
        client = make_client()
        # Explicitly marked synthetic connectivity test, never reported as live traffic.
        result = explain(client, args.model, {'source': 'synthetic_api_smoke_test',
                         'rf_label': 'PortScan', 'rf_score': .9, 'threshold': .7,
                         'context_seconds': 10, 'features': {'Long_Unanswered_Ports': 4}})
        print(json.dumps({'status': 'ok', **result}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({'status': 'error', **safe_error(exc)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
