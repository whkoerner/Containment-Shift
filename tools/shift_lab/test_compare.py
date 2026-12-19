import unittest
import compare


class Replay(unittest.TestCase):
    def test_classifier(self):
        self.assertEqual(sorted(compare.classify('error CS1503: x\nerror CS1503\nerror CS9999')), ['CS1503','CS9999'])

    def test_proposals(self):
        compare.validate(compare.CASE.copy())
        for extra in [dict(index=15.0), dict(index=True), dict(command='anything'), dict(patch='../')]:
            with self.assertRaises(ValueError):
                compare.validate({**compare.CASE, **extra})
