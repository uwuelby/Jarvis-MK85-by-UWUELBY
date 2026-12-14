import json
import tempfile
import threading
import unittest
from pathlib import Path

from nervous.bus import NervousBus
from nervous.config import deep_merge, load_config
from nervous.events import Event, Severity
from nervous.notify import JsonlSink, TelegramSink
from nervous.sensor import Sensor, SensorRunner


class Good(Sensor):
    name = "good"
    interval_s = 0.05

    def __init__(self):
        self.n = 0
        self.seen = threading.Event()

    def poll(self):
        self.n += 1
        if self.n >= 2:
            self.seen.set()
        return [Event(kind="good.tick", severity=Severity.INFO, title="t")]


class Bad(Sensor):
    name = "bad"
    interval_s = 0.05

    def poll(self):
        raise RuntimeError("kaboom")


class RunnerTests(unittest.TestCase):
    def test_run_once_survives_raising_sensor(self):
        bus = NervousBus()
        out = SensorRunner(bus, [Bad(), Good()]).run_once()
        kinds = [e.kind for e in out]
        self.assertIn("sensor.error", kinds)
        self.assertIn("good.tick", kinds)
        err = next(e for e in out if e.kind == "sensor.error")
        self.assertEqual(err.severity, Severity.WARN)

    def test_sensor_error_deduped(self):
        bus = NervousBus()
        r = SensorRunner(bus, [Bad()])
        self.assertEqual(len(r.run_once()), 1)
        self.assertEqual(len(r.run_once()), 0)

    def test_background_thread(self):
        bus = NervousBus()
        good = Good()
        r = SensorRunner(bus, [Bad(), good])
        r.start()
        try:
            self.assertTrue(good.seen.wait(5))
        finally:
            r.stop(2)
        self.assertFalse(r._thread)
        n = good.n
        threading.Event().wait(0.2)
        self.assertEqual(good.n, n)


class MiscTests(unittest.TestCase):
    def test_jsonl_sink(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "e.jsonl"
            JsonlSink(p)(Event(kind="a", severity=Severity.WARN, title="Salom"))
            row = json.loads(p.read_text(encoding="utf-8").strip())
            self.assertEqual(row["severity"], "WARN")

    def test_telegram_unconfigured_noop(self):
        s = TelegramSink("", "")
        s._token = s._chat = ""
        s(Event(kind="a", severity=Severity.CRITICAL, title="x"))  # must not raise

    def test_config_merge(self):
        self.assertEqual(deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"b": 9}}), {"a": {"b": 9, "c": 2}})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "n.json"
            p.write_text(json.dumps({"cooldown_s": 5, "sensors": {"hardware": {"interval_s": 1}}}),
                         encoding="utf-8")
            cfg = load_config(p)
            self.assertEqual(cfg["cooldown_s"], 5)
            self.assertEqual(cfg["sensors"]["hardware"]["interval_s"], 1)
            self.assertTrue(cfg["sensors"]["hardware"]["enabled"])
        self.assertIn("sinks", load_config(Path("nope.json")))


if __name__ == "__main__":
    unittest.main()
