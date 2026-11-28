import json
import threading
import time
from types import SimpleNamespace

import pytest

from scripts.demo.live_llm import AlertReasoner, evidence_for, explain, read_key, safe_error


def record():
    return dict(flow_id='flow-1', triggered=True, src='a', dst='b',
                emitted_epoch=time.time(), label='PortScan', anomaly_score=.9,
                threshold=.7, scenario='SECRET_GROUND_TRUTH')


def test_key_markdown_and_ambiguity(tmp_path, monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    path = tmp_path / 'key.md'
    key = 'AIza' + 'x' * 35
    path.write_text('# Key\n```\n' + key + '\n```')
    assert read_key(path) == key
    path.write_text(key + '\nAIza' + 'y' * 35)
    with pytest.raises(ValueError, match='exactly one'):
        read_key(path)
    auth_key = 'AQ.' + 'z' * 50
    path.write_text(auth_key)
    assert read_key(path) == auth_key


def test_evidence_excludes_ground_truth_and_payload():
    data = evidence_for(record(), {'Long_Connections': 4, 'scenario': 'secret', 'payload': 'secret'})
    assert data['features'] == {'Long_Connections': 4.0}
    assert 'secret' not in json.dumps(data).lower()


def test_background_nonblocking_cooldown_and_errors(tmp_path):
    entered, release = threading.Event(), threading.Event()
    def create(**kwargs):
        entered.set()
        release.wait(3)
        raise RuntimeError('sensitive-provider-body')
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    worker = AlertReasoner(tmp_path, client=client, max_calls=1)
    worker.submit(record(), {})
    assert entered.wait(1)
    worker.submit(record(), {})
    assert worker.accepted == 1 and worker.skipped == 1
    release.set()
    worker.close()
    worker.close()
    rows = [json.loads(x) for x in (tmp_path / 'llm_results.jsonl').read_text().splitlines()]
    assert {x['status'] for x in rows} == {'error', 'skipped'}
    assert 'sensitive-provider-body' not in json.dumps(rows)
    assert worker.summary()['errors'] == 1


def test_bad_response_rejected():
    response = SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content='{}'))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: response)))
    with pytest.raises(ValueError, match='assessment'):
        explain(client, 'test', {})


def test_safe_error_never_contains_exception_text():
    assert 'SECRET' not in json.dumps(safe_error(RuntimeError('SECRET')))


def test_success_and_cooldown(tmp_path):
    data = dict(assessment='Uncertain', confidence=.6, severity='Warning',
                explanation='Can kiem tra them', evidence=['4 ports'],
                limitations=['One device'], recommendations=['Inspect source'])
    response = SimpleNamespace(id='response-test', model='test-model', usage=None,
        choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content=json.dumps(data)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: response)))
    worker = AlertReasoner(tmp_path, client=client, max_calls=6)
    worker.submit(record(), {'Long_Connections': 4})
    worker.submit(record(), {'Long_Connections': 5})
    worker.close()
    rows = [json.loads(x) for x in (tmp_path / 'llm_results.jsonl').read_text().splitlines()]
    result = next(x for x in rows if x['status'] == 'ok')
    assert result['response'] == data and result['mitigation_executed'] is False
    assert result['alert_to_result_s'] >= 0
    assert any(x.get('reason') == 'cooldown' for x in rows)
    assert worker.summary()['successful'] == 1
