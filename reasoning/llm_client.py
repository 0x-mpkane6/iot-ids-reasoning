"""Remote reasoning via LLM API (Section IV-E)."""
from __future__ import annotations

import json
import re
from typing import Protocol

from .prompt import verify_integrity
from .types import LLMResponse, Prompt, Severity


class IntegrityError(RuntimeError):
    """Raised when a received prompt fails hash verification (eq. 26)."""


class LLMClient(Protocol):
    def reason(self, prompt: Prompt, context_label: str,
               default_mitigations: tuple[str, ...]) -> LLMResponse: ...


def _severity_from_confidence(confidence: float) -> Severity:
    if confidence >= 0.85:
        return Severity.CRITICAL
    if confidence >= 0.70:
        return Severity.WARNING
    return Severity.NORMAL


class MockLLM:
    """Deterministic, offline stand-in for an LLM.

    Lets the whole pipeline run (and be unit-tested) with no network or API key.
    It derives confidence from the anomaly value in the telemetry block and
    returns the context's default mitigations.
    """

    def __init__(self, confidence_bias: float = 0.0):
        self._bias = confidence_bias

    def reason(self, prompt: Prompt, context_label: str,
               default_mitigations: tuple[str, ...]) -> LLMResponse:
        if not verify_integrity(prompt):
            raise IntegrityError("prompt hash mismatch (eq. 26) - discarding")

        anomaly = self._parse_anomaly(prompt.text)
        confidence = max(0.0, min(anomaly + 0.02 + self._bias, 0.99))
        return LLMResponse(
            label=context_label,
            confidence=round(confidence, 2),
            mitigation=default_mitigations,
            severity=_severity_from_confidence(confidence),
            raw="mock",
        )

    @staticmethod
    def _parse_anomaly(text: str) -> float:
        for token in text.replace(",", " ").split():
            if token.startswith("anomaly="):
                try:
                    return float(token.split("=", 1)[1])
                except ValueError:
                    return 0.5
        return 0.5




PROVIDERS = {
    "gpt-4-turbo": (None, "gpt-4-turbo"),
    "deepseek": ("https://api.deepseek.com", "deepseek-chat"),
    "llama": ("http://localhost:11434/v1", "llama3.1"),
}


class OpenAICompatibleLLM:
    """Real LLM client over any OpenAI-compatible Chat Completions endpoint."""

    def __init__(self, provider: str = "gpt-4-turbo", api_key: str | None = None,
                 model: str | None = None, base_url: str | None = None,
                 timeout: float = 30.0, no_system: bool = False,
                 use_json_mode: bool = True):
        from openai import OpenAI

        preset_url, preset_model = PROVIDERS.get(provider, (None, provider))
        self._model = model or preset_model
        self._no_system = no_system          # for models with no system role (e.g. Gemma)
        self._use_json_mode = use_json_mode   # response_format=json_object; off for Gemma/llama.cpp
        self._client = OpenAI(
            api_key=api_key or "not-needed-for-local",
            base_url=base_url or preset_url,
            timeout=timeout,
        )

    def reason(self, prompt: Prompt, context_label: str,
               default_mitigations: tuple[str, ...]) -> LLMResponse:
        if not verify_integrity(prompt):
            raise IntegrityError("prompt hash mismatch (eq. 26) - discarding")

        instruction = ("You are an IoT intrusion-reasoning assistant. Reply with a single "
                       "JSON object only, keys: revised_label, confidence (0-1), severity "
                       "(Normal|Warning|Critical), mitigation (list).")
        if self._no_system:
            messages = [{"role": "user", "content":
                         instruction + "\n\n" + prompt.text + "\n\nReply ONLY with JSON like "
                         '{"revised_label":"...","confidence":0.0,"severity":"...","mitigation":["..."]}'}]
        else:
            messages = [{"role": "system", "content": instruction},
                        {"role": "user", "content": prompt.text}]
        kwargs = {"model": self._model, "messages": messages, "temperature": 0.0}
        if self._use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        completion = self._client.chat.completions.create(**kwargs)
        raw = completion.choices[0].message.content or "{}"
        return self._parse(raw, context_label, default_mitigations)

    @staticmethod
    def _extract_json(raw: str) -> str:
        """Pull the JSON object out of prose or ```json fences that some models add."""
        s = re.sub(r"```(?:json)?", "", raw).strip()
        i, j = s.find("{"), s.rfind("}")
        return s[i:j + 1] if 0 <= i < j else s

    @staticmethod
    def _parse(raw: str, context_label: str,
               default_mitigations: tuple[str, ...]) -> LLMResponse:
        try:
            data = json.loads(OpenAICompatibleLLM._extract_json(raw))
        except json.JSONDecodeError:
            data = {}
        label = str(data.get("revised_label", context_label))
        confidence = float(data.get("confidence", 0.0))
        mitigation = data.get("mitigation") or list(default_mitigations)
        if isinstance(mitigation, str):
            mitigation = [mitigation]
        sev_raw = str(data.get("severity", "")).capitalize()
        try:
            severity = Severity(sev_raw)
        except ValueError:
            severity = _severity_from_confidence(confidence)
        return LLMResponse(
            label=label,
            confidence=max(0.0, min(confidence, 1.0)),
            mitigation=tuple(mitigation),
            severity=severity,
            raw=raw,
        )
