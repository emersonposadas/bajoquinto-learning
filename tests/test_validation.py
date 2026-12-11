import unittest
from engine.validation import compare


class CountAuditTests(unittest.TestCase):
    def test_counts_are_not_timing_validation(self):
        rows = compare([1.2, 1.4, 1.6], [dict(id='open_1', start=1, end=2)],
                       [dict(course=1, audible_attack_count=3)])
        self.assertTrue(rows[0]['count_matches'])
        self.assertIsNone(rows[0]['exact_event_matches'])
        self.assertIsNone(rows[0]['timing_accuracy_ms'])

    def test_extras_missing_and_half_open_boundaries(self):
        blocks = [dict(id='open_1', start=1, end=2), dict(id='open_2', start=2, end=3)]
        rows = compare([1, 1.1, 1.2, 1.3, 2], blocks,
                       [dict(course=n, audible_attack_count=3) for n in (1, 2)])
        self.assertEqual([r['candidate_count'] for r in rows], [4, 1])
        self.assertFalse(any(r['count_matches'] for r in rows))

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            compare([float('nan')], [], [])
