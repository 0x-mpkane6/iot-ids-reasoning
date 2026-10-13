from __future__ import annotations

import numpy as np
import psutil

from .config import EnergyModel, TelemetryBaseline
from .types import Telemetry


class EnergyMeter:

    def __init__(self, model: EnergyModel | None = None):
        self._m = model or EnergyModel()

    def instantaneous_power(self, cpu_percent: float) -> float:
        frac = max(0.0, min(cpu_percent, 100.0)) / 100.0
        return self._m.p_idle_w + (self._m.p_max_w - self._m.p_idle_w) * frac

    def estimate(self, cpu_percent: float, duration_s: float) -> float:
        duration_s = max(duration_s, 0.0)

        n_steps = max(int(round(duration_s / self._m.delta_tau_s)), 1)
        p = self.instantaneous_power(cpu_percent)
        return float(p * self._m.delta_tau_s * n_steps)


class TelemetryCollector:

    def __init__(self, energy_meter: EnergyMeter | None = None,
                 cpu_interval: float = 0.1, memory_source: str = "process"):
        self._energy = energy_meter or EnergyMeter()
        self._cpu_interval = cpu_interval
        self._memory_source = memory_source
        psutil.cpu_percent(interval=None)

    def collect(self, latency_ms: float, anomaly_score: float,
                duration_s: float | None = None) -> Telemetry:
        cpu = float(psutil.cpu_percent(
            interval=self._cpu_interval if self._cpu_interval else None))
        if self._memory_source == "system":
            mem_mb = float(psutil.virtual_memory().used) / 1e6
        else:
            mem_mb = float(psutil.Process().memory_info().rss) / 1e6
        dur = duration_s if duration_s is not None else latency_ms / 1000.0
        energy = self._energy.estimate(cpu, dur)
        return Telemetry(
            cpu_percent=cpu,
            memory_mb=mem_mb,
            latency_ms=float(latency_ms),
            energy_j=energy,
            anomaly_score=float(anomaly_score),
        )


def normalize_telemetry(t: Telemetry,
                        baseline: TelemetryBaseline) -> tuple[float, ...]:
    raw = np.asarray(t.as_vector(), dtype=float)
    cap = np.asarray(baseline.as_vector(), dtype=float)
    normalized = np.clip(raw / cap, 0.0, 1.0)
    return tuple(round(float(v), 3) for v in normalized)
