from __future__ import annotations

from dataclasses import dataclass, field

from .types import LLMResponse


@dataclass
class MitigationDispatcher:

    dispatched: list[dict] = field(default_factory=list)

    def dispatch(self, response: LLMResponse) -> dict:
        action = {
            "label": response.label,
            "severity": response.severity.value,
            "confidence": response.confidence,
            "actions": list(response.mitigation),
        }
        self.dispatched.append(action)
        return action
