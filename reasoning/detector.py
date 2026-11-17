"""Anomaly detection using the ML-based IDS (Section IV-B)."""
from __future__ import annotations

from typing import Protocol

import numpy as np

from .types import DetectionResult

BENIGN_ALIASES = {"benign", "normal"}


class ProbabilisticModel(Protocol):
    """Minimal interface the pipeline needs from a trained IDS model."""

    classes_: np.ndarray

    def predict_proba(self, X: np.ndarray) -> np.ndarray: ...


class MLBasedIDS:
    """Wraps a trained classifier f_theta and produces a DetectionResult.

    Complexity O(n * d) per inference (eq. 15).
    """

    def __init__(self, model: ProbabilisticModel, benign_label: str | None = None):
        if not hasattr(model, "predict_proba") or not hasattr(model, "classes_"):
            raise TypeError("model must expose predict_proba() and classes_")
        self._model = model
        self._classes = [str(c) for c in model.classes_]
        self._benign_label = self._resolve_benign(benign_label)

    def _resolve_benign(self, benign_label: str | None) -> str | None:
        if benign_label is not None:
            return benign_label
        for c in self._classes:
            if c.strip().lower() in BENIGN_ALIASES:
                return c
        return None

    def detect(self, x_norm: np.ndarray) -> DetectionResult:
        """Classify a *normalized* feature vector x~_t -> (label, s_t, probs)."""
        x = np.asarray(x_norm, dtype=float).reshape(1, -1)
        proba = np.asarray(self._model.predict_proba(x)[0], dtype=float)
        probs = {c: float(p) for c, p in zip(self._classes, proba)}

        best_idx = int(np.argmax(proba))
        label = self._classes[best_idx]

        if self._benign_label is not None and self._benign_label in probs:

            anomaly_score = 1.0 - probs[self._benign_label]
        else:

            anomaly_score = float(np.max(proba))

        return DetectionResult(
            label=label,
            anomaly_score=float(np.clip(anomaly_score, 0.0, 1.0)),
            class_probabilities=probs,
        )
