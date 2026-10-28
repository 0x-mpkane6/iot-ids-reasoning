from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def shannon_entropy(probabilities: np.ndarray) -> float:
    p = np.asarray(probabilities, dtype=float)
    p = p[p > 0.0]
    if p.size == 0:
        return 0.0
    return float(-np.sum(p * np.log(p)))


@dataclass(frozen=True)
class Normalizer:

    mu: np.ndarray
    sigma: np.ndarray

    @classmethod
    def fit(cls, baseline: np.ndarray) -> "Normalizer":
        X = np.asarray(baseline, dtype=float)
        if X.ndim != 2:
            raise ValueError("baseline must be a 2-D array (samples x features)")
        mu = X.mean(axis=0)
        sigma = X.std(axis=0)

        sigma = np.where(sigma == 0.0, 1.0, sigma)
        return cls(mu=mu, sigma=sigma)

    def transform(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        if x.shape[-1] != self.mu.shape[0]:
            raise ValueError(
                f"feature dim {x.shape[-1]} != fitted dim {self.mu.shape[0]}"
            )
        return (x - self.mu) / self.sigma
