"""Synthetic bench cases only, no board measurements."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from three_levels import evaluate, run
from studio.trace import Trace


def signal(seq, a, b):
    return Trace(seq, 4500, [(5060, 4940)] * 200 + [(a,b)] * 800, "UART")


class ThreeLevels(unittest.TestCase):
    def setUp(self):
        self.cal = signal(1, 3343, 3257)
        self.hold = signal(2, 4252, 4148)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b, self.o = [Path(temp.name) / (x + ".csv") for x in ("cal", "hold", "new")]
        self.cal.write(self.a)
        self.hold.write(self.b)

    def apply(self):
        return run(self.a, 5000, 3300, self.b, 4200, self.b, self.o)

    def test_calibration(self):
        before = self.a.read_bytes(), self.b.read_bytes()
        report = self.apply()
        self.assertEqual(report, json.loads(self.o.with_suffix(".json").read_text()))
        self.assertEqual([c["before_mV"] for c in report["independent_hold"]], [52,-52])
        self.assertEqual([c["after_mV"] for c in report["independent_hold"]], [0,0])
        converted = Trace.read(self.o)
        self.assertEqual(converted.source, "UART_CAL")
        self.assertEqual(converted.rows[300], (4200,4200))
        self.assertEqual(before, (self.a.read_bytes(), self.b.read_bytes()))
        with self.assertRaises(FileExistsError):
            self.apply()

    def test_independent_check_cannot_change_fit(self):
        first, a = evaluate(self.cal, 5000, 3300, self.hold, 4200)
        other, b = evaluate(self.cal, 5000, 3300, self.hold, 4180)
        self.assertEqual(first, other)
        self.assertEqual(b[0]["after_mV"]-a[0]["after_mV"], 20)

    def test_wrong_event_or_units(self):
        for middle, hold in [(4,self.hold), (4200,self.cal), (4200,signal(2,3350,3260)),
                             (4200,signal(2,4252,4940))]:
            with self.assertRaises(ValueError):
                evaluate(self.cal, 5000, 3300, hold, middle)

    def test_bounce_drift_and_short_pulse(self):
        for trace, index in [(self.cal,390), (self.hold,410)]:
            trace.rows[index] = (5060,4940)
            with self.assertRaises(ValueError):
                evaluate(self.cal, 5000, 3300, self.hold, 4200)
            trace.rows[index] = trace.rows[index-1]
        self.hold.rows[:200] = [(5150,4940)] * 200
        with self.assertRaises(ValueError):
            evaluate(self.cal, 5000, 3300, self.hold, 4200)

    def test_simulated_source(self):
        self.hold.source = "SYNTHETIC"
        self.hold.write(self.b)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertFalse(self.o.exists())


if __name__ == "__main__":
    unittest.main()
