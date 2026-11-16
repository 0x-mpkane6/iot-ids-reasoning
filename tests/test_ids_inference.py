"""Validate scaler persistence, probability order, and inference batch invariance."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
import torch

from scripts.ids_models.neural import FlowNetwork, transform_features
from scripts.ids_models.runtime import load_bundle

ROOT = Path(__file__).resolve().parents[1]


class SavedNeuralInferenceTest(unittest.TestCase):
    def test_signed_log_handles_negative_zero_and_extreme_finite_values(self):
        x = np.array([[-1e20, -1, 0, 1, 1e20]], dtype=np.float32)
        actual = transform_features(x, "signed_log1p_standard")
        expected = np.sign(x.astype(np.float64)) * np.log1p(np.abs(x.astype(np.float64)))
        np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-7)
        self.assertTrue(np.isfinite(actual).all())
        self.assertEqual(actual.dtype, np.float32)
        np.testing.assert_array_equal(x, transform_features(x))

    def test_saved_models_match_training_scaler_and_network(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(12, 79)).astype(np.float32)
        x[:, 0] *= 100000
        x[:, 1] = 7  # exercise constant-feature scaling
        columns = [f"f{i}" for i in range(79)]
        frame = pd.DataFrame(x, columns=columns)
        for name, mode, pooling in ((name, mode, pooling) for name in ("cnn", "lstm", "cnn_lstm") for mode in (None, "signed_log1p_standard") for pooling in ("last", "flatten")):
            with self.subTest(model=name, preprocessing=mode, pooling=pooling), tempfile.TemporaryDirectory() as directory:
                config = json.loads((ROOT / f"configs/{name}.json").read_text())
                config["num_threads"] = 1
                config["preprocessing"] = mode
                config["sequence_pooling"] = pooling
                transformed = transform_features(frame, mode)
                scaler = StandardScaler().fit(transformed)
                torch.manual_seed(42)
                network = FlowNetwork(79, 3, config).eval()
                with torch.inference_mode():
                    expected = network(torch.from_numpy(scaler.transform(transformed))).softmax(1).numpy()
                classes = ["Normal", "Scan", "Mirai"]
                checkpoint = {"features": columns, "target": "Cat", "classes": classes,
                              "state_dict": network.state_dict(),
                              "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(),
                              "metadata": {"parameters": config}}
                path = Path(directory) / "model.pt"
                torch.save(checkpoint, path)
                model = load_bundle(path)["model"]
                actual = model.predict_proba(frame)
                np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-7)
                np.testing.assert_allclose(actual.sum(axis=1), 1, atol=1e-6)
                self.assertEqual(model.classes_.tolist(), classes)
                chunks = np.concatenate([model.predict_proba(frame.iloc[:5]), model.predict_proba(frame.iloc[5:])])
                np.testing.assert_allclose(actual, chunks, rtol=1e-6, atol=1e-7)
                with self.assertRaises(ValueError):
                    model.predict_proba(frame[columns[::-1]])
                bad = frame.copy()
                bad.iloc[0, 0] = np.inf
                with self.assertRaises(ValueError):
                    model.predict_proba(bad)


if __name__ == "__main__":
    unittest.main()
