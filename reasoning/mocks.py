from __future__ import annotations

import numpy as np

CLASSES = ("BENIGN", "brute force", "DoS", "DDoS", "port scanning")


class DummyModel:

    def __init__(self, verdict_label: str, verdict_score: float,
                 classes: tuple[str, ...] = CLASSES):
        if verdict_label not in classes:
            raise ValueError(f"{verdict_label!r} not in {classes}")
        self.classes_ = np.array(classes)
        self._label = verdict_label
        self._score = float(np.clip(verdict_score, 0.0, 1.0))

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(X)
        n = X.shape[0]
        proba = np.zeros((n, len(self.classes_)), dtype=float)
        label_idx = int(np.where(self.classes_ == self._label)[0][0])
        benign_idx = int(np.where(self.classes_ == "BENIGN")[0][0])
        if self._label == "BENIGN":
            proba[:, benign_idx] = self._score

            rest = (1.0 - self._score) / (len(self.classes_) - 1)
            for j in range(len(self.classes_)):
                if j != benign_idx:
                    proba[:, j] = rest
        else:
            proba[:, label_idx] = self._score
            proba[:, benign_idx] = 1.0 - self._score
        return proba


class EnsembleModel:

    def __init__(self, models: list):
        if not models:
            raise ValueError("need at least one model")
        self.models = models
        self.classes_ = models[0].classes_

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        stacked = np.stack([m.predict_proba(X) for m in self.models], axis=0)
        return stacked.mean(axis=0)


FIG12_BRUTE_FORCE_SCORES = {
    "DT": 0.91, "KNN": 0.89, "RF": 0.94, "LSTM": 0.96, "CNN": 0.92,
    "Hybrid CNN and LSTM": 0.97,
}


def brute_force_models() -> dict[str, DummyModel]:
    return {name: DummyModel("brute force", score)
            for name, score in FIG12_BRUTE_FORCE_SCORES.items()}


def benign_model() -> DummyModel:
    return DummyModel("BENIGN", 0.98)
