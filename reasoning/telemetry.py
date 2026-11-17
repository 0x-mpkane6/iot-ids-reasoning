"""Telemetry collection and normalization (Section IV-C) + energy model (eq. 29)."""
from __future__ import annotations

import numpy as np
import psutil

from .config import EnergyModel, TelemetryBaseline
from .types import Telemetry


class EnergyMeter:
    """Software energy estimator approximating the paper's eq. 29.

    True reproduction uses a wattmeter. Here instantaneous power is modeled from
    CPU utilization: P = P_idle + (P_max - P_idle) * (cpu/100), integrated over
    the cycle. For constant power this collapses to E = P * T.
    """

    def __init__(self, model: EnergyModel | None = None):
        self._m = model or EnergyModel()

    def instantaneous_power(self, cpu_percent: float) -> float:
        frac = max(0.0, min(cpu_percent, 100.0)) / 100.0
        return self._m.p_idle_w + (self._m.p_max_w - self._m.p_idle_w) * frac

    def estimate(self, cpu_percent: float, duration_s: float) -> float:
        """E_t = sum_i P_i * delta_tau (eq. 29), constant-power approximation."""
        duration_s = max(duration_s, 0.0)

        n_steps = max(int(round(duration_s / self._m.delta_tau_s)), 1)
        p = self.instantaneous_power(cpu_percent)
        return float(p * self._m.delta_tau_s * n_steps)


class TelemetryCollector:
    """Collects a live telemetry snapshot on the edge gateway.

    cpu_interval: seconds to sample CPU over. psutil.cpu_percent(interval=None)
        returns a meaningless value on the first call and measures "since last
        call" afterwards, so a small blocking interval is used to get a real,
        trustworthy reading. Set to 0 only if you prime cpu_percent yourself.
    memory_source: "process" = RSS of this IDS process (what our software uses);
        "system" = whole-device used memory (closer to the paper's scale).
    """

    def __init__(self, energy_meter: EnergyMeter | None = None,
                 cpu_interval: float = 0.1, memory_source: str = "process"):
        self._energy = energy_meter or EnergyMeter()
        self._cpu_interval = cpu_interval
        self._memory_source = memory_source
        psutil.cpu_percent(interval=None)

    def collect(self, latency_ms: float, anomaly_score: float,
                duration_s: float | None = None) -> Telemetry:
        """Build m_t. `latency_ms` is the measured local IDS inference time."""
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
    """m~_t = m_t (elementwise-divide) m-bar, clipped to [0, 1]^5 (eq. 17-19)."""
    raw = np.asarray(t.as_vector(), dtype=float)
    cap = np.asarray(baseline.as_vector(), dtype=float)
    normalized = np.clip(raw / cap, 0.0, 1.0)
    return tuple(round(float(v), 3) for v in normalized)
