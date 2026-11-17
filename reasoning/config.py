"""Configuration: operational constraints and telemetry baseline."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None


@dataclass(frozen=True)
class Constraints:
    """Runtime operational constraints (Algorithm 1 + eq. 30-32)."""

    tau_alert: float = 0.70
    gamma_min: float = 0.60
    t_max_s: float = 1.5
    e_budget_j: float = 100.0
    prompt_max_bytes: int = 1200


@dataclass(frozen=True)
class TelemetryBaseline:
    """Capacity vector m-bar used to normalize telemetry (eq. 17).

    Defaults are the paper's: [100, 2048, 50, 300, 1].
    """

    cpu: float = 100.0
    memory_mb: float = 2048.0
    latency_ms: float = 50.0
    energy_j: float = 300.0
    anomaly: float = 1.0

    def as_vector(self) -> tuple[float, float, float, float, float]:
        return (self.cpu, self.memory_mb, self.latency_ms, self.energy_j,
                self.anomaly)


@dataclass(frozen=True)
class EnergyModel:
    """Power model for the software energy estimator (eq. 29).

    Defaults approximate a Raspberry Pi 4 Model B (idle ~2.7 W, load ~6.4 W).
    Replace with wattmeter readings for a faithful hardware reproduction.
    """

    p_idle_w: float = 2.7
    p_max_w: float = 6.4
    delta_tau_s: float = 0.010


@dataclass(frozen=True)
class Config:
    constraints: Constraints = Constraints()
    baseline: TelemetryBaseline = TelemetryBaseline()
    energy: EnergyModel = EnergyModel()

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        """Build a Config from a plain dict, using paper defaults for missing keys."""
        data = data or {}
        return cls(
            constraints=Constraints(**data.get("constraints", {})),
            baseline=TelemetryBaseline(**data.get("baseline", {})),
            energy=EnergyModel(**data.get("energy", {})),
        )

    @classmethod
    def from_json(cls, path: str | Path | None = None) -> "Config":
        """Load config from a JSON file (stdlib only), falling back to defaults."""
        import json

        if path is None:
            return cls()
        p = Path(path)
        if not p.exists():
            return cls()
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        """Load config from YAML, falling back to paper defaults for any missing key."""
        if path is None or yaml is None:
            return cls()
        p = Path(path)
        if not p.exists():
            return cls()
        data = yaml.safe_load(p.read_text()) or {}
        return cls.from_dict(data)

    def to_dict(self) -> dict:
        return {
            "constraints": asdict(self.constraints),
            "baseline": asdict(self.baseline),
            "energy": asdict(self.energy),
        }
