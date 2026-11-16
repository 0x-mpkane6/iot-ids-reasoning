"""Load saved sklearn bundles or portable PyTorch state-dict checkpoints."""
from pathlib import Path
import joblib


def load_bundle(path):
    path = Path(path)
    if path.suffix == ".pt":
        import torch
        from scripts.ids_models.neural import NeuralPredictor
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
        return {"model": NeuralPredictor(checkpoint), "features": checkpoint["features"],
                "target": checkpoint["target"], "classes": checkpoint["classes"],
                "metadata": checkpoint["metadata"]}
    return joblib.load(path)
