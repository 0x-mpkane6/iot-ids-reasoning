"""Protect accepted baselines while allowing isolated experiments."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.ids_models import frozen


class FrozenBaselineTest(unittest.TestCase):
    def test_protected_output_requires_explicit_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "lock.json"
            manifest.write_text(json.dumps({"models": {"DecisionTree": {"frozen": True}}}))
            with patch.object(frozen, "LOCK", manifest), patch.object(frozen, "ROOT", root):
                for category, folder in [("train", "models"), ("evaluate", "evaluation")]:
                    canonical = root / folder / "DecisionTree"
                    with self.assertRaises(ValueError):
                        frozen.protect_output("DecisionTree", canonical, category)
                    frozen.protect_output("DecisionTree", canonical, category, overwrite=True)
                    frozen.protect_output("DecisionTree", root / "experiments", category)
                    frozen.protect_output("CNN", root / folder / "CNN", category)

    def test_modified_frozen_file_is_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / "artifact.txt"
            data.write_text("accepted model")
            manifest = root / "lock.json"
            manifest.write_text(json.dumps({"data_files": {}, "models": {
                "DecisionTree": {"frozen": True, "files": {"artifact.txt": frozen.sha256(data)}}
            }}))
            with patch.object(frozen, "LOCK", manifest), patch.object(frozen, "ROOT", root):
                frozen.verify_frozen("DecisionTree")
                data.write_text("changed model")
                with self.assertRaises(ValueError):
                    frozen.verify_frozen("DecisionTree")


if __name__ == "__main__":
    unittest.main()
