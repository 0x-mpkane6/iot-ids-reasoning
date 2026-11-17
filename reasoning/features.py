"""Traffic monitoring, feature extraction and normalization (Section IV-A)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def shannon_entropy(probabilities: np.ndarray) -> float:
    """Entropy-based feature H(f) = -sum p_i log p_i (eq. 6).

    Captures protocol / TCP-flag diversity; improves resilience to
    polymorphic and obfuscation-based attacks.
    """
    p = np.asarray(probabilities, dtype=float)
    p = p[p > 0.0]
    if p.size == 0:
        return 0.0
    return float(-np.sum(p * np.log(p)))


@dataclass(frozen=True)
class Normalizer:
    """Z-score normalization operator N (eq. 4-5).

    mu, sigma are estimated over a baseline *benign* dataset so that
    classification boundaries are invariant to absolute scale and device.
    Complexity is O(n) per vector (eq. 8).
    """

    mu: np.ndarray
    sigma: np.ndarray

    @classmethod
    def fit(cls, baseline: np.ndarray) -> "Normalizer":
        """Estimate mu and sigma from a benign baseline matrix (T x n)."""
        X = np.asarray(baseline, dtype=float)
        if X.ndim != 2:
            raise ValueError("baseline must be a 2-D array (samples x features)")
        mu = X.mean(axis=0)
        sigma = X.std(axis=0)

        sigma = np.where(sigma == 0.0, 1.0, sigma)
        return cls(mu=mu, sigma=sigma)

    def transform(self, x: np.ndarray) -> np.ndarray:
        """Map x_t into the standardized feature domain: x~_t = (x_t - mu)/sigma."""
        x = np.asarray(x, dtype=float)
        if x.shape[-1] != self.mu.shape[0]:
            raise ValueError(
                f"feature dim {x.shape[-1]} != fitted dim {self.mu.shape[0]}"
            )
        return (x - self.mu) / self.sigma
