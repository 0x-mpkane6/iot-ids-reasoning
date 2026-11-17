"""Prompt construction, integrity hashing and semantic similarity (Section IV-D/E)."""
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
    """h(pi_t) = HASH(pi_t) (eq. 25)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_prompt(normalized_telemetry: tuple[float, ...],
                 context: AttackContext,
                 constraints: Constraints,
                 reasoning_mode: str = "cot") -> Prompt:
    """ENCODE(m~_t, R(y_t)) -> signed, size-bounded prompt (eq. 20-22, 25).

    If the full prompt exceeds B_max, the reasoning-instruction block is
    truncated first, preserving telemetry + context (the constrained
    concatenation of eq. 22, minimizing semantic loss).
    """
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
    """Acceptance condition h(pi_t) == h(pi_received_t) (eq. 26)."""
    return _hash(prompt.text) == prompt.integrity_hash


def prompt_similarity(a: Prompt, b: Prompt) -> float:
    """Cosine similarity between two prompts (eq. 23) for few-shot retrieval.

    Uses a simple bag-of-characters embedding so it needs no heavy model,
    matching the paper's "lightweight semantic memory" idea.
    """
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
