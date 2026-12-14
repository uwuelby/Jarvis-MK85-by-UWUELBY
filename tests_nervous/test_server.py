import json
import unittest

from nervous.events import Severity
from nervous.sensors.server import ServerTelemetrySensor


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.status = 200
        self.latency = 0.01
        self.fail = None
        self.tps = {"tps": 20.0, "online": 10}

    def fetcher(self, url, timeout):
        if self.fail:
            raise self.fail
        if url.endswith("/tps"):
            return 200, json.dumps(self.tps)
        self.clock.t += self.latency
        return self.status, ""

    def connector(self, host, port, timeout):
        if self.fail:
            raise self.fail
        self.clock.t += self.latency

    def sensor(self, targets):
        return ServerTelemetrySensor(targets, fetcher=self.fetcher, connector=self.connector,
                                     clock=self.clock)

    HTTP = {"name": "api", "type": "http", "url": "http://x/health", "slow_ms": 500}

    def test_up_no_events(self):
        self.assertEqual(self.sensor([self.HTTP]).poll(), [])

    def test_down_on_exception_with_proposal(self):
        self.fail = OSError("refused")
        ev = self.sensor([self.HTTP]).poll()[0]
        self.assertEqual((ev.kind, ev.severity), ("server.down", Severity.CRITICAL))
        self.assertEqual(ev.dedup_key, "server.down.api")
        self.assertEqual(ev.proposed_action["capability"], "server_restart")
        self.assertEqual(ev.proposed_action["args"], {"target": "api"})

    def test_down_on_500(self):
        self.status = 503
        self.assertEqual(self.sensor([self.HTTP]).poll()[0].kind, "server.down")

    def test_3xx_is_up(self):
        self.status = 302
        self.assertEqual(self.sensor([self.HTTP]).poll(), [])

    def test_slow(self):
        self.latency = 1.0
        ev = self.sensor([self.HTTP]).poll()[0]
        self.assertEqual((ev.kind, ev.severity), ("server.slow", Severity.WARN))

    def test_recovered(self):
        s = self.sensor([self.HTTP])
        self.fail = OSError("x")
        s.poll()
        self.fail = None
        out = s.poll()
        self.assertEqual([e.kind for e in out], ["server.recovered"])
        self.assertEqual(out[0].severity, Severity.INFO)
        self.assertEqual(s.poll(), [])

    def test_tcp(self):
        t = {"name": "mc", "type": "tcp", "host": "h", "port": 25565}
        s = self.sensor([t])
        self.assertEqual(s.poll(), [])
        self.fail = ConnectionRefusedError()
        self.assertEqual(s.poll()[0].kind, "server.down")

    def test_tps_low(self):
        t = {**self.HTTP, "tps_url": "http://x/tps"}
        self.tps = {"tps": 12.0, "online": 10}
        out = self.sensor([t]).poll()
        self.assertEqual([(e.kind, e.severity) for e in out], [("server.tps", Severity.WARN)])

    def test_online_spike(self):
        t = {**self.HTTP, "tps_url": "http://x/tps"}
        s = self.sensor([t])
        self.assertEqual(s.poll(), [])
        self.tps = {"tps": 20.0, "online": 16}
        out = s.poll()
        self.assertEqual(out[0].kind, "server.online_spike")
        self.tps = {"tps": 20.0, "online": 20}  # +25%, no spike
        self.assertEqual(s.poll(), [])


if __name__ == "__main__":
    unittest.main()
