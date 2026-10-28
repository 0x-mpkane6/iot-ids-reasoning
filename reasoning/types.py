from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):

    NORMAL = "Normal"
    WARNING = "Warning"
    CRITICAL = "Critical"


@dataclass(frozen=True)
class DetectionResult:

    label: str
    anomaly_score: float
    class_probabilities: dict[str, float]


@dataclass(frozen=True)
class Telemetry:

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

    text: str
    size_bytes: int
    integrity_hash: str
    reasoning_mode: str


@dataclass(frozen=True)
class LLMResponse:

    label: str
    confidence: float
    mitigation: tuple[str, ...]
    severity: Severity
    raw: str = ""


@dataclass(frozen=True)
class PipelineResult:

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
