"""Synthetic values only. No bench measurement is represented here."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from calibrate import Trace, fit, read, run


class Calibration(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ref, self.event, self.out = [Path(folder.name) / (f + '.csv')
                                          for f in ['ref', 'event', 'out']]
        # Independent channel gains and offsets. 5.0 / 4.2 V reference levels.
        self.trace = Trace(3, 4500, [(5060, 4940)] * 200 + [(4252, 4148)] * 800, 'UART')
        self.trace.write(self.ref)
        Trace(5, 4500, [(5060, 4940)] * 200 + [(4656, 4544)] * 800, 'UART').write(self.event)

    def test_two_channels(self):
        old = [f.read_bytes() for f in [self.ref, self.event]]
        info = run(self.ref, 5000, 4200, self.event, self.out)
        self.assertEqual(old, [f.read_bytes() for f in [self.ref, self.event]])
        self.assertEqual(json.loads(self.out.with_suffix('.json').read_text()), info)
        result = Trace.read(self.out)
        self.assertEqual((result.seq, result.source, result.limit), (5, 'UART_CAL', 4446))
        self.assertEqual(result.rows, [(5000, 5000)] * 200 + [(4600, 4600)] * 800)
        self.assertEqual(info['extrapolated_points'], [0, 0])
        with self.assertRaises(FileExistsError):
            run(self.ref, 5000, 4200, self.event, self.out)
        with self.assertRaises(ValueError):
            read(self.out)

    def test_extrapolation(self):
        Trace(7, 4500, [(4050, 3950)] * 1000, 'UART').write(self.event)
        meta = run(self.ref, 5000, 4200, self.event, self.out)
        self.assertEqual(meta['extrapolated_points'], [1000, 1000])

    def test_reject_confusing_units(self):
        for high, low in [(4200, 5000), (5, 4), (5000, 4990), (12001, 4100), (5500, 4000)]:
            with self.assertRaises(ValueError):
                fit(self.trace, high, low)

    def test_reject_short_event_and_missing_channel(self):
        self.trace.rows[380] = (5060, 4940)
        with self.assertRaises(ValueError):
            fit(self.trace, 5000, 4200)
        self.trace.rows = [(a, 4940) for a, b in self.trace.rows]
        self.trace.rows[380] = (4252, 4940)
        with self.assertRaises(ValueError):
            fit(self.trace, 5000, 4200)

    def test_input_validation(self):
        for source, n in [('SYNTHETIC', 2), ('UART_CAL', 2), ('UART', 1)]:
            Trace(1, 4500, [(5000,) * n] * 1000, source).write(self.ref)
            with self.assertRaises(ValueError):
                read(self.ref)
        self.ref.write_text('bad,header')
        with self.assertRaises(ValueError):
            read(self.ref)


if __name__ == '__main__':
    unittest.main()
