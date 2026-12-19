import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import trial


class Tests(unittest.TestCase):
    def test_only_bounded_integers_reach_template(self):
        for value in [True, -1, 10000, '1);', None, 1.5]:
            with self.assertRaises(ValueError):
                trial.render(dict(index=value, wait=9))

    def test_retry_and_protect_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'run'
            ask = Mock(side_effect=[{}, dict(index=1, wait=10)])
            self.assertTrue(trial.run(dest, 'fake', 20, ask, Mock(return_value='SHIFT_PASS 1')))
            self.assertEqual(len(json.loads((dest/'report.json').read_text())['attempts']), 2)
            with self.assertRaises(FileExistsError):
                trial.run(dest, 'fake', 20, ask)

    def test_never_reroll_a_failure(self):
        with tempfile.TemporaryDirectory() as d:
            ask = Mock(return_value=dict(index=1, wait=10))
            self.assertFalse(trial.run(Path(d)/'run', 'fake', 20, ask, Mock(side_effect=RuntimeError('bad'))))
            self.assertEqual(ask.call_count, 1)
