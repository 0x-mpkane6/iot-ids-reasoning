"""Canonical recipes stay fixed while explicit experiment configs remain possible."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.ids_models import frozen


class ModelConfigLockTest(unittest.TestCase):
    def test_config_and_implementation_tampering_are_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = root / 'config.json'
            config.write_text('{"trees": 100}')
            source = root / 'train.py'
            source.write_text('# frozen implementation')
            manifest = root / 'lock.json'
            manifest.write_text(json.dumps({'models': {'RF': {
                'config_file': 'config.json', 'sha256': frozen.sha256(config),
                'parameters': {'trees': 100}, 'library_versions': {'sklearn': 'test'},
                'implementation_sha256': {'train.py': frozen.sha256(source)}}}}))
            with patch.object(frozen, 'ROOT', root), patch.object(frozen, 'CONFIG_LOCK', manifest), patch('scripts.RandomForest.common.versions', return_value={'sklearn': 'test'}):
                frozen.verify_model_config('RF', config)
                config.write_text('{"trees": 200}')
                with self.assertRaisesRegex(ValueError, 'config changed'):
                    frozen.verify_model_config('RF', config)
                frozen.verify_model_config('RF', root / 'experiment.json')
                config.write_text('{"trees": 100}')
                source.write_text('# changed implementation')
                with self.assertRaisesRegex(ValueError, 'implementation changed'):
                    frozen.verify_model_config('RF', config)


if __name__ == '__main__':
    unittest.main()
