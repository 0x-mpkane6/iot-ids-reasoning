"""Unit + integration tests for the reasoning layer (Algorithm 1) and its IoTID20 adapter."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reasoning.config import Config, TelemetryBaseline
from reasoning.detector import MLBasedIDS
from reasoning.features import Normalizer, shannon_entropy
from reasoning.llm_client import IntegrityError, MockLLM
from reasoning.mocks import DummyModel, EnsembleModel, brute_force_models
from reasoning.prompt import build_prompt, prompt_similarity, verify_integrity
from reasoning.telemetry import EnergyMeter, TelemetryCollector, normalize_telemetry
from reasoning.pipeline import SemanticIDSPipeline
from reasoning import context as ctx
from reasoning.integrations import iotid20
from reasoning.types import Telemetry

RF_BUNDLE = ROOT / iotid20.MODEL_BUNDLES["RandomForest"]
PROCESSED = ROOT / "dataset/processed/iotid20"


@pytest.fixture
def normalizer() -> Normalizer:
    rng = np.random.default_rng(0)
    return Normalizer.fit(rng.normal(size=(200, 12)))


def test_entropy_zero_for_single_category():
    assert shannon_entropy([1.0]) == 0.0


def test_entropy_positive_for_uniform():
    assert shannon_entropy([0.5, 0.5]) == pytest.approx(np.log(2))


def test_normalizer_centers_baseline(normalizer):
    assert np.allclose(normalizer.transform(normalizer.mu), 0.0, atol=1e-9)


def test_normalizer_rejects_wrong_dim(normalizer):
    with pytest.raises(ValueError):
        normalizer.transform(np.zeros(5))


def test_anomaly_score_is_one_minus_benign():
    det = MLBasedIDS(DummyModel("brute force", 0.9), benign_label="BENIGN")
    res = det.detect(np.zeros(12))
    assert res.label == "brute force"
    assert res.anomaly_score == pytest.approx(0.9)


def test_ensemble_averages_votes():
    ens = EnsembleModel(list(brute_force_models().values()))
    res = MLBasedIDS(ens, benign_label="BENIGN").detect(np.zeros(12))
    assert 0.90 < res.anomaly_score < 0.95


def test_detector_rejects_bad_model():
    with pytest.raises(TypeError):
        MLBasedIDS(object())


def test_telemetry_normalization_bounds():
    t = Telemetry(cpu_percent=80, memory_mb=4096, latency_ms=25,
                  energy_j=150, anomaly_score=0.9)
    norm = normalize_telemetry(t, TelemetryBaseline())
    assert all(0.0 <= v <= 1.0 for v in norm)
    assert norm[0] == pytest.approx(0.8)
    assert norm[1] == pytest.approx(1.0)


def test_energy_scales_with_cpu_and_time():
    meter = EnergyMeter()
    assert meter.estimate(100, 1.0) > meter.estimate(0, 1.0) > 0


def test_prompt_respects_size_bound():
    c = Config().constraints
    p = build_prompt((0.5,) * 5, ctx.describe("brute force"), c, "cot")
    assert p.size_bytes <= c.prompt_max_bytes


def test_prompt_integrity_roundtrip():
    c = Config().constraints
    assert verify_integrity(build_prompt((0.5,) * 5, ctx.describe("DoS"), c))


def test_prompt_similarity_self_is_one():
    c = Config().constraints
    p = build_prompt((0.5,) * 5, ctx.describe("DDoS"), c)
    assert prompt_similarity(p, p) == pytest.approx(1.0)


def test_mock_llm_detects_tampering():
    c = Config().constraints
    p = build_prompt((0.5,) * 5, ctx.describe("DoS"), c)
    tampered = p.__class__(text=p.text + " x", size_bytes=p.size_bytes,
                           integrity_hash=p.integrity_hash,
                           reasoning_mode=p.reasoning_mode)
    with pytest.raises(IntegrityError):
        MockLLM().reason(tampered, "DoS", ())


@pytest.fixture
def attack_pipeline(normalizer):
    ens = EnsembleModel(list(brute_force_models().values()))
    return SemanticIDSPipeline(
        detector=MLBasedIDS(ens, benign_label="BENIGN"),
        normalizer=normalizer, llm=MockLLM())


def test_benign_does_not_trigger_llm(normalizer):
    pipe = SemanticIDSPipeline(
        detector=MLBasedIDS(DummyModel("BENIGN", 0.98), benign_label="BENIGN"),
        normalizer=normalizer, llm=MockLLM())
    res = pipe.process(np.zeros(12))
    assert res.triggered is False
    assert res.llm_response is None


def test_attack_triggers_and_is_accepted(attack_pipeline):
    res = attack_pipeline.process(np.zeros(12))
    assert res.triggered is True
    assert res.accepted is True
    assert res.llm_response.severity.value in {"Warning", "Critical"}


def test_attack_respects_latency_and_energy(attack_pipeline):
    res = attack_pipeline.process(np.zeros(12))
    assert res.total_latency_s <= attack_pipeline.config.constraints.t_max_s
    assert res.total_energy_j <= attack_pipeline.config.constraints.e_budget_j


def test_low_confidence_is_rejected(normalizer):
    ens = EnsembleModel([DummyModel("brute force", 0.75)])
    pipe = SemanticIDSPipeline(
        detector=MLBasedIDS(ens, benign_label="BENIGN"),
        normalizer=normalizer, llm=MockLLM(confidence_bias=-0.5))
    res = pipe.process(np.zeros(12))
    assert res.triggered is True
    assert res.accepted is False


def test_iotid20_context_covers_all_classes():
    for label in ["Normal", "DoS", "Mirai", "Scan", "MITM ARP Spoofing"]:
        assert iotid20.describe(label).label == label


def test_identity_normalizer_is_passthrough():
    norm = iotid20.identity_normalizer(5)
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    assert np.allclose(norm.transform(x), x)


def test_iotid20_describe_unknown_label_falls_back():
    ctx_unknown = iotid20.describe("totally-unknown-attack")
    assert "Investigate manually" in ctx_unknown.description
    assert ctx_unknown.default_mitigations


@pytest.mark.skipif(not RF_BUNDLE.exists(), reason="RandomForest bundle not present")
def test_real_rf_pipeline_on_iotid20():
    pd = pytest.importorskip("pandas")
    bundle = iotid20.load_bundle(RF_BUNDLE)
    features = bundle["features"]
    assert len(features) == 79
    detector = MLBasedIDS(bundle["model"], benign_label="Normal")
    normalizer = iotid20.identity_normalizer(len(features))
    collector = TelemetryCollector(cpu_interval=0)
    pipe = SemanticIDSPipeline(detector=detector, normalizer=normalizer,
                               llm=MockLLM(), telemetry=collector,
                               context_resolver=iotid20.describe)

    frame = pd.read_csv(iotid20.ensure_test_csv(PROCESSED), usecols=["Cat", *features])
    attack = frame[frame["Cat"] != "Normal"].head(10)
    benign = frame[frame["Cat"] == "Normal"].head(10)
    assert not attack.empty and not benign.empty

    triggered = 0
    for _, record in attack.iterrows():
        res = pipe.process(record[features].to_numpy(dtype="float32"))
        assert res.detection.label in set(bundle["classes"])
        if res.triggered:
            triggered += 1
            if res.accepted:
                assert len(res.llm_response.mitigation) >= 1
                assert res.total_latency_s <= pipe.config.constraints.t_max_s
    attack_alert_rate = triggered / len(attack)
    assert attack_alert_rate >= 0.7, f"only {attack_alert_rate:.0%} of attack rows raised an alert"

    benign_skips = sum(
        not pipe.process(record[features].to_numpy(dtype="float32")).triggered
        for _, record in benign.iterrows()
    )
    benign_skip_rate = benign_skips / len(benign)
    assert benign_skip_rate >= 0.7, f"only {benign_skip_rate:.0%} of benign rows skipped the LLM"
