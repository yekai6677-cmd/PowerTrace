"""Synthetic DC observations only. Run as a script."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import meter


ROWS = [('3300', 'DC,100,3260,8,3230,10'),
        ('5000', 'DC,100,4960,8,4930,6'),
        ('4100', 'DC,100,4070,8,4010,9')]


class Acceptance(unittest.TestCase):
    def test_physical_limit_requires_interior_point_and_passing_k4(self):
        self.assertEqual(meter.threshold(ROWS, '4500'), (4460, 4430))
        for bad in ['3300', '5000', '5200', 'NaN', '4.5 V', '']:
            with self.assertRaises(ValueError):
                meter.threshold(ROWS, bad)
        for bad in [('4300', ROWS[2][1]), ('4100', 'DC,100,4070,81,4010,9')]:
            with self.assertRaises(ValueError):
                meter.threshold(ROWS[:2]+[bad], '4500')

    def test_each_raw_limit_requires_k1_headroom(self):
        self.assertEqual(meter.threshold(ROWS, '4940'), (4900, 4870))
        for target in ('4941', '4990'):
            with self.assertRaisesRegex(ValueError, '60 mV'):
                meter.threshold(ROWS, target)
        # CH1 has enough headroom. CH2 has a slightly different gain.
        separate = [ROWS[0], ('5000', 'DC,100,4960,8,4890,6'), ROWS[2]]
        with self.assertRaisesRegex(ValueError, 'CH2'):
            meter.threshold(separate, '4940')

    def test_k4_is_independent_and_both_channels_must_pass(self):
        result = meter.assess(ROWS)
        self.assertEqual([ch['error_mV'] for ch in result['channels']], [10, -20])
        self.assertTrue(result['passed'])
        for value, passed in [('4220', True), ('4221', False)]:
            result = meter.assess(ROWS[:2] + [(value, 'DC,100,4160,8,4050,9')])
            self.assertEqual(result['passed'], passed)
            self.assertEqual(result['channels'][1]['offset_mV'], 70)


if __name__ == '__main__':
    unittest.main()
