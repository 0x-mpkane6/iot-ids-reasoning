"""Evaluate DecisionTree using the shared IDS pipeline."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.ids_models.evaluate import main

if __name__ == "__main__":
    main("DecisionTree")
