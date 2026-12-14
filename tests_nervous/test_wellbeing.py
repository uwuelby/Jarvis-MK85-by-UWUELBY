import time
import unittest

from nervous.events import Severity
from nervous.sensors.wellbeing import FocusSessionSensor, NightOwlSensor


def at_hour(h, minute=0):
    return time.mktime((2025, 3, 10, h, minute, 0, 0, 0, -1))


class NightOwlTests(unittest.TestCase):
    def make(self, hour, idle=0.0):
        self.now = at_hour(hour)
        self.idle = idle
        return NightOwlSensor(clock=lambda: self.now, idle_reader=lambda: self.idle)

    def test_hours(self):
        for h, expect in ((1, False), (2, True), (4, True), (5, False), (14, False)):
            out = self.make(h).poll()
            self.assertEqual(bool(out), expect, h)

    def test_event_shape(self):
        ev = self.make(3).poll()[0]
        self.assertEqual((ev.kind, ev.severity), ("wellbeing.night", Severity.WARN))

    def test_idle_suppresses(self):
        self.assertEqual(self.make(3, idle=600).poll(), [])

    def test_internal_60min_repeat_limit(self):
        s = self.make(2)
        self.assertEqual(len(s.poll()), 1)
        self.now += 30 * 60
        self.assertEqual(s.poll(), [])
        self.now += 31 * 60
        self.assertEqual(len(s.poll()), 1)


class FocusTests(unittest.TestCase):
    def test_break_after_120(self):
        t = [0.0]
        idle = [0.0]
        s = FocusSessionSensor(clock=lambda: t[0], idle_reader=lambda: idle[0])
        self.assertEqual(s.poll(), [])
        t[0] = 119 * 60
        self.assertEqual(s.poll(), [])
        t[0] = 121 * 60
        out = s.poll()
        self.assertEqual(out[0].kind, "wellbeing.break")
        self.assertEqual(out[0].severity, Severity.INFO)
        t[0] = 130 * 60
        self.assertEqual(s.poll(), [])  # once per session

    def test_idle_resets(self):
        t = [0.0]
        idle = [0.0]
        s = FocusSessionSensor(clock=lambda: t[0], idle_reader=lambda: idle[0])
        s.poll()
        t[0] = 100 * 60
        idle[0] = 400
        s.poll()
        idle[0] = 0
        t[0] = 101 * 60
        s.poll()
        t[0] = 200 * 60  # only 99 min since restart
        self.assertEqual(s.poll(), [])
        t[0] = 222 * 60
        self.assertEqual(len(s.poll()), 1)


if __name__ == "__main__":
    unittest.main()
