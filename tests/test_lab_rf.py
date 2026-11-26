import unittest
import numpy as np
from scripts.demo.lab_rf import LABELS, metrics


class EvaluationTests(unittest.TestCase):
    def test_benign_controls_and_early_misses_remain_in_metrics(self):
        scenarios = ['normal', 'burst', 'unavailable', 'scan', 'scan']
        samples = [dict(run='heldout', flow_id=str(i), scenario=scenario,
                        label=LABELS[scenario], timestamp=float(i), emitted_epoch=i + 2.)
                   for i, scenario in enumerate(scenarios)]
        result = metrics(samples, np.array([0., 0., 0., .4, .9]), live_emission=True)
        self.assertEqual(result['confusion_matrix_normal_scan'], [[3, 0], [1, 1]])
        self.assertEqual(result['scan_precision'], 1.)
        self.assertEqual(result['scan_recall'], .5)
        self.assertEqual(result['scan_episodes'][0]['first_alert_probe_number'], 2)
        self.assertEqual(result['scan_episodes'][0]['live_delay_s'], 3.)
        offline = metrics(samples, np.array([0., 0., 0., .4, .9]))
        self.assertIsNone(offline['scan_episodes'][0]['live_delay_s'])


if __name__ == '__main__':
    unittest.main()
