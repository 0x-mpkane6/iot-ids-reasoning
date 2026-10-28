from __future__ import annotations

import hashlib

import numpy as np

from .config import Constraints
from .context import AttackContext
from .types import Prompt

TELEMETRY_FIELDS = ("cpu", "memory", "latency", "energy", "anomaly")

_REASONING_INSTRUCTIONS = {
    "zero-shot": (
        "Classify the attack from the telemetry and context. Return JSON with "
        "keys: revised_label, confidence (0-1), severity "
        "(Normal|Warning|Critical), mitigation (list)."
    ),
    "few-shot": (
        "Given similar past incidents, assess pattern similarity, then classify. "
        "Return JSON: revised_label, confidence (0-1), severity, mitigation (list)."
    ),
    "cot": (
        "Reason step by step: link each telemetry metric to the attack context, "
        "derive severity, then recommend mitigations. Return JSON: revised_label, "
        "confidence (0-1), severity (Normal|Warning|Critical), mitigation (list)."
    ),
}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_prompt(normalized_telemetry: tuple[float, ...],
                 context: AttackContext,
                 constraints: Constraints,
                 reasoning_mode: str = "cot") -> Prompt:
    mode = reasoning_mode if reasoning_mode in _REASONING_INSTRUCTIONS else "cot"

    telem = ", ".join(
        f"{name}={val}" for name, val in zip(TELEMETRY_FIELDS, normalized_telemetry)
    )
    block_telemetry = f"[TELEMETRY] {telem}"
    block_context = (
        f"[CONTEXT] class={context.label}; {context.description}"
    )
    block_instructions = f"[TASK] {_REASONING_INSTRUCTIONS[mode]}"

    def assemble(instr: str) -> str:
        return "\n".join([block_telemetry, block_context, instr])

    text = assemble(block_instructions)

    if len(text.encode("utf-8")) > constraints.prompt_max_bytes:
        head = (block_telemetry + "\n" + block_context + "\n[TASK] ").encode("utf-8")
        budget = max(constraints.prompt_max_bytes - len(head), 0)
        trimmed = _REASONING_INSTRUCTIONS[mode].encode("utf-8")[:budget].decode(
            "utf-8", errors="ignore"
        )
        text = assemble("[TASK] " + trimmed)

    return Prompt(
        text=text,
        size_bytes=len(text.encode("utf-8")),
        integrity_hash=_hash(text),
        reasoning_mode=mode,
    )


def verify_integrity(prompt: Prompt) -> bool:
    return _hash(prompt.text) == prompt.integrity_hash


def prompt_similarity(a: Prompt, b: Prompt) -> float:
    def embed(text: str) -> np.ndarray:
        vec = np.zeros(128, dtype=float)
        for ch in text:
            o = ord(ch)
            if o < 128:
                vec[o] += 1.0
        return vec

    va, vb = embed(a.text), embed(b.text)
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))
