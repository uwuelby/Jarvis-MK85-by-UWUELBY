import os
import unittest
from types import SimpleNamespace

from nervous.events import Severity
from nervous.sensors.hardware import HardwareSensor


class AccessDenied(Exception):
    pass


class NoSuchProcess(Exception):
    pass


class FakeProc:
    def __init__(self, pid, name, mb, exc=None):
        self.pid, self._name, self._mb, self._exc = pid, name, mb, exc

    def name(self):
        if self._exc:
            raise self._exc()
        return self._name

    def memory_info(self):
        return SimpleNamespace(rss=int(self._mb * 1024 * 1024))


class FakePsutil:
    AccessDenied = AccessDenied
    NoSuchProcess = NoSuchProcess

    def __init__(self, ram=50.0, cpu=10.0, disk_used=50.0, procs=None, battery=None):
        self.ram, self.cpu, self.disk_used, self.battery = ram, cpu, disk_used, battery
        self.procs = procs or []

    def virtual_memory(self):
        return SimpleNamespace(percent=self.ram)

    def cpu_percent(self, interval=None):
        return self.cpu

    def disk_usage(self, path):
        return SimpleNamespace(percent=self.disk_used)

    def sensors_battery(self):
        return self.battery

    def process_iter(self, *a, **k):
        return iter(self.procs)


PROCS = [
    FakeProc(4, "System", 9000),
    FakeProc(100, "svchost.exe", 8000),
    FakeProc(os.getpid(), "python.exe", 7000),
    FakeProc(200, "explorer.exe", 6000),
    FakeProc(300, "chrome.exe", 5000),
    FakeProc(301, "secret.exe", 4000, exc=AccessDenied),
    FakeProc(302, "gone.exe", 3000, exc=NoSuchProcess),
    FakeProc(400, "code.exe", 2000),
]


class HardwareTests(unittest.TestCase):
    def test_ram_ok(self):
        self.assertEqual(HardwareSensor(FakePsutil(ram=70)).poll(), [])

    def test_ram_warn_and_critical(self):
        w = HardwareSensor(FakePsutil(ram=86, procs=PROCS)).poll()
        c = HardwareSensor(FakePsutil(ram=96, procs=PROCS)).poll()
        self.assertEqual(w[0].severity, Severity.WARN)
        self.assertEqual(c[0].severity, Severity.CRITICAL)
        self.assertEqual(w[0].dedup_key, "hardware.ram")

    def test_top_processes_skip_denied(self):
        ev = HardwareSensor(FakePsutil(ram=90, procs=PROCS)).poll()[0]
        top = ev.data["top_processes"]
        self.assertEqual(len(top), 5)
        names = [p["name"] for p in top]
        self.assertNotIn("secret.exe", names)
        self.assertNotIn("gone.exe", names)
        self.assertEqual(set(top[0]), {"name", "pid", "rss_mb"})

    def test_proposal_excludes_system_and_self(self):
        ev = HardwareSensor(FakePsutil(ram=90, procs=PROCS)).poll()[0]
        act = ev.proposed_action
        self.assertEqual(act["capability"], "process_kill")
        self.assertEqual(act["args"]["pids"], [300])
        self.assertNotIn(os.getpid(), act["args"]["pids"])

    def test_no_proposal_when_only_system_procs(self):
        procs = [FakeProc(4, "System", 9000), FakeProc(5, "lsass.exe", 100)]
        ev = HardwareSensor(FakePsutil(ram=99, procs=procs)).poll()[0]
        self.assertIsNone(ev.proposed_action)

    def test_missing_sensors_temperatures_is_silent(self):
        ps = FakePsutil()
        self.assertFalse(hasattr(ps, "sensors_temperatures"))
        self.assertEqual(HardwareSensor(ps).poll(), [])

    def test_missing_battery_function(self):
        ps = FakePsutil()
        del FakePsutil.sensors_battery
        try:
            self.assertEqual(HardwareSensor(ps).poll(), [])
        finally:
            FakePsutil.sensors_battery = lambda self: self.battery

    def test_cpu_sustained(self):
        ps = FakePsutil(cpu=95)
        s = HardwareSensor(ps)
        self.assertEqual(s.poll(), [])
        self.assertEqual(s.poll(), [])
        out = s.poll()
        self.assertEqual(out[0].kind, "hardware.cpu")
        self.assertEqual(out[0].severity, Severity.WARN)

    def test_cpu_streak_resets(self):
        ps = FakePsutil(cpu=95)
        s = HardwareSensor(ps)
        s.poll(); s.poll()
        ps.cpu = 10
        s.poll()
        ps.cpu = 95
        self.assertEqual(s.poll(), [])
        self.assertEqual(s.poll(), [])

    def test_disk(self):
        warn = HardwareSensor(FakePsutil(disk_used=92)).poll()
        crit = HardwareSensor(FakePsutil(disk_used=97)).poll()
        self.assertEqual(warn[0].severity, Severity.WARN)
        self.assertEqual(crit[0].severity, Severity.CRITICAL)

    def test_battery(self):
        b = SimpleNamespace(percent=15, power_plugged=False)
        self.assertEqual(HardwareSensor(FakePsutil(battery=b)).poll()[0].severity, Severity.WARN)
        b = SimpleNamespace(percent=5, power_plugged=False)
        self.assertEqual(HardwareSensor(FakePsutil(battery=b)).poll()[0].severity, Severity.CRITICAL)
        b = SimpleNamespace(percent=5, power_plugged=True)
        self.assertEqual(HardwareSensor(FakePsutil(battery=b)).poll(), [])


if __name__ == "__main__":
    unittest.main()
