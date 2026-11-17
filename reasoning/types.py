"""Immutable data types that flow through the pipeline (Section IV)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    """Severity level rho* returned by the LLM (eq. 24)."""

    NORMAL = "Normal"
    WARNING = "Warning"
    CRITICAL = "Critical"


@dataclass(frozen=True)
class DetectionResult:
    """Output of the ML-based IDS stage (Section IV-B).

    anomaly_score is s_t in [0, 1]: the probability mass assigned to
    non-benign hypotheses (eq. 11 / eq. 13).
    """

    label: str
    anomaly_score: float
    class_probabilities: dict[str, float]


@dataclass(frozen=True)
class Telemetry:
    """Raw system-state vector m_t collected on alert (eq. 16)."""

    cpu_percent: float
    memory_mb: float
    latency_ms: float
    energy_j: float
    anomaly_score: float

    def as_vector(self) -> tuple[float, float, float, float, float]:
        return (self.cpu_percent, self.memory_mb, self.latency_ms,
                self.energy_j, self.anomaly_score)


@dataclass(frozen=True)
class Prompt:
    """Encoded, size-bounded, signed prompt pi_t (Section IV-D, IV-E)."""

    text: str
    size_bytes: int
    integrity_hash: str
    reasoning_mode: str


@dataclass(frozen=True)
class LLMResponse:
    """Refined, semantically enriched output of the LLM (eq. 24).

    <y-hat*, gamma*, mu*, rho*> = <label, confidence, mitigation, severity>.
    """

    label: str
    confidence: float
    mitigation: tuple[str, ...]
    severity: Severity
    raw: str = ""


@dataclass(frozen=True)
class PipelineResult:
    """End-to-end result for one traffic window (Algorithm 1)."""

    triggered: bool
    detection: DetectionResult
    telemetry: Telemetry | None = None
    normalized_telemetry: tuple[float, ...] | None = None
    prompt: Prompt | None = None
    llm_response: LLMResponse | None = None
    accepted: bool = False
    rejected_reason: str | None = None
    total_latency_s: float = 0.0
    total_energy_j: float = 0.0
    constraints_ok: bool = True
