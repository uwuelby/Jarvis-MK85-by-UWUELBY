import unittest

from nervous.bus import NervousBus
from nervous.events import Event, Severity


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def ev(sev=Severity.INFO, key="k", kind="hardware.ram"):
    return Event(kind=kind, severity=sev, title="t", dedup_key=key)


class BusTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.bus = NervousBus(cooldown_s=300, clock=self.clock)
        self.got = []
        self.bus.subscribe("*", self.got.append)

    def test_dedup_within_cooldown(self):
        self.assertTrue(self.bus.publish(ev()))
        self.assertFalse(self.bus.publish(ev()))
        self.assertEqual(len(self.got), 1)

    def test_cooldown_expires(self):
        self.bus.publish(ev())
        self.clock.t += 301
        self.assertTrue(self.bus.publish(ev()))

    def test_escalation_bypasses_cooldown(self):
        self.assertTrue(self.bus.publish(ev(Severity.WARN)))
        self.assertTrue(self.bus.publish(ev(Severity.CRITICAL)))
        self.assertFalse(self.bus.publish(ev(Severity.WARN)))

    def test_no_key_never_suppressed(self):
        self.assertTrue(self.bus.publish(ev(key=None)))
        self.assertTrue(self.bus.publish(ev(key=None)))

    def test_handler_exception_isolated(self):
        def boom(e):
            raise RuntimeError("x")
        self.bus.subscribe("*", boom)
        with self.assertLogs("nervous.bus", level="ERROR"):
            self.assertTrue(self.bus.publish(ev(key=None)))
        self.assertEqual(len(self.got), 1)

    def test_prefix_and_severity_filter(self):
        a, b = [], []
        self.bus.subscribe("hardware", a.append)
        self.bus.subscribe("server", b.append)
        hi = []
        self.bus.subscribe("*", hi.append, min_severity=Severity.CRITICAL)
        self.bus.publish(ev(key=None))
        self.bus.publish(ev(Severity.CRITICAL, key=None))
        self.assertEqual((len(a), len(b), len(hi)), (2, 0, 1))

    def test_unsubscribe(self):
        extra = []
        un = self.bus.subscribe("*", extra.append)
        un()
        self.bus.publish(ev(key=None))
        self.assertEqual(extra, [])

    def test_history_ring_buffer(self):
        for _ in range(250):
            self.bus.publish(ev(key=None))
        self.assertEqual(len(self.bus.history(1000)), 200)
        self.assertEqual(len(self.bus.history(5)), 5)

    def test_to_dict_json_safe(self):
        import json
        e = Event(kind="a", severity=Severity.WARN, title="t", data={"x": {1, 2}, "o": object()})
        json.dumps(e.to_dict())


if __name__ == "__main__":
    unittest.main()
