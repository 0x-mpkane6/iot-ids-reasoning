"""The LLM-Integrated ML-based IDS pipeline (Algorithm 1, Section IV-F)."""
from __future__ import annotations

import time

import numpy as np

from . import context as ctx
from .config import Config
from .detector import MLBasedIDS
from .features import Normalizer
from .llm_client import IntegrityError, LLMClient
from .mitigation import MitigationDispatcher
from .prompt import build_prompt
from .telemetry import TelemetryCollector, normalize_telemetry
from .types import PipelineResult


class SemanticIDSPipeline:
    """Orchestrates detection + LLM reasoning entirely from the edge gateway."""

    def __init__(self, detector: MLBasedIDS, normalizer: Normalizer,
                 llm: LLMClient, config: Config | None = None,
                 telemetry: TelemetryCollector | None = None,
                 dispatcher: MitigationDispatcher | None = None,
                 reasoning_mode: str = "cot",
                 context_resolver=None):
        self.detector = detector
        self.normalizer = normalizer
        self.llm = llm
        self.config = config or Config()
        self.telemetry = telemetry or TelemetryCollector()
        self.dispatcher = dispatcher or MitigationDispatcher()
        self.reasoning_mode = reasoning_mode


        self.context_resolver = context_resolver or ctx.describe

    def process(self, x_raw: np.ndarray) -> PipelineResult:
        """Run one traffic window x_t through the full pipeline (Algorithm 1)."""
        c = self.config.constraints
        t_start = time.perf_counter()


        t_ids_0 = time.perf_counter()
        x_norm = self.normalizer.transform(np.asarray(x_raw, dtype=float))
        detection = self.detector.detect(x_norm)
        t_ids = time.perf_counter() - t_ids_0


        if detection.anomaly_score < c.tau_alert:
            return PipelineResult(
                triggered=False,
                detection=detection,
                total_latency_s=time.perf_counter() - t_start,
            )


        telem = self.telemetry.collect(
            latency_ms=t_ids * 1000.0,
            anomaly_score=detection.anomaly_score,
        )
        norm_telem = normalize_telemetry(telem, self.config.baseline)


        attack_ctx = self.context_resolver(detection.label)
        prompt = build_prompt(norm_telem, attack_ctx, c, self.reasoning_mode)


        t_llm_0 = time.perf_counter()
        rejected_reason: str | None = None
        accepted = False
        llm_response = None
        try:
            llm_response = self.llm.reason(
                prompt, attack_ctx.label, attack_ctx.default_mitigations
            )
            if llm_response.confidence < c.gamma_min:
                rejected_reason = (
                    f"confidence {llm_response.confidence:.2f} < "
                    f"gamma_min {c.gamma_min}"
                )
            else:
                accepted = True
        except IntegrityError as e:
            rejected_reason = str(e)
        t_llm = time.perf_counter() - t_llm_0


        if accepted and llm_response is not None:
            self.dispatcher.dispatch(llm_response)

        total_latency = time.perf_counter() - t_start
        total_energy = self.telemetry._energy.estimate(
            telem.cpu_percent, total_latency
        )
        constraints_ok = (
            total_latency <= c.t_max_s and total_energy <= c.e_budget_j
        )

        return PipelineResult(
            triggered=True,
            detection=detection,
            telemetry=telem,
            normalized_telemetry=norm_telem,
            prompt=prompt,
            llm_response=llm_response,
            accepted=accepted,
            rejected_reason=rejected_reason,
            total_latency_s=total_latency,
            total_energy_j=total_energy,
            constraints_ok=constraints_ok,
        )

    def process_stream(self, stream) -> list[PipelineResult]:
        """Line 1: loop over a feature stream {x_t}."""
        return [self.process(x) for x in stream]
