import sys
import unittest

from nervous.actions import ActionRouter
from nervous.events import Event, Severity
from nervous.persona import voice


class FakeGate:
    def __init__(self, block=None):
        self.block = block
        self.calls = []

    def check_or_block(self, capability, args=None, *, source="jarvis"):
        self.calls.append((capability, args, source))
        return self.block


def kill_event():
    return Event(kind="hardware.ram", severity=Severity.WARN, title="RAM 90%",
                 proposed_action={"capability": "process_kill",
                                  "args": {"pids": [1]}, "label": "chrome ni yopish"})


class ActionTests(unittest.TestCase):
    def test_blocked_never_executes(self):
        ran = []
        gate = FakeGate({"blocked": True, "message": "Tasdiq kerak"})
        r = ActionRouter(gate)
        r.register("process_kill", lambda e: ran.append(1) or "killed")
        res = r.execute(kill_event())
        self.assertEqual(ran, [])
        self.assertFalse(res["allowed"])
        self.assertFalse(res["executed"])
        self.assertEqual(gate.calls[0], ("process_kill", {"pids": [1]}, "nervous"))

    def test_propose_does_not_execute_even_if_allowed(self):
        ran = []
        r = ActionRouter(FakeGate())
        r.register("process_kill", lambda e: ran.append(1) or "killed")
        self.assertTrue(r.propose(kill_event())["allowed"])
        self.assertEqual(ran, [])

    def test_allowed_executes_registered(self):
        r = ActionRouter(FakeGate())
        r.register("process_kill", lambda e: "killed")
        res = r.execute(kill_event())
        self.assertTrue(res["executed"])
        self.assertEqual(res["result"], "killed")

    def test_no_default_executor_for_kill(self):
        res = ActionRouter(FakeGate()).execute(kill_event())
        self.assertTrue(res["allowed"])
        self.assertFalse(res["executed"])

    def test_analyze_traceback_default(self):
        ev = Event(kind="clipboard.traceback", severity=Severity.INFO, title="t",
                   data={"hint": "pip install x"},
                   proposed_action={"capability": "nervous:analyze_traceback", "args": {}})
        res = ActionRouter(FakeGate()).execute(ev)
        self.assertEqual(res["result"], "pip install x")

    def test_gate_exception_means_blocked(self):
        class Bad:
            def check_or_block(self, *a, **k):
                raise RuntimeError("x")
        res = ActionRouter(Bad()).execute(kill_event())
        self.assertFalse(res["allowed"])

    def test_no_proposal(self):
        ev = Event(kind="a", severity=Severity.INFO, title="t")
        self.assertFalse(ActionRouter(FakeGate()).propose(ev)["allowed"])

    def test_import_nervous_is_lightweight(self):
        import nervous  # noqa: F401
        for heavy in ("core.autonomy.gate", "business.models"):
            self.assertNotIn(heavy, sys.modules)


class PersonaTests(unittest.TestCase):
    def test_critical_terse(self):
        ev = Event(kind="x", severity=Severity.CRITICAL, title="RAM 97%")
        line = voice(ev)
        self.assertLessEqual(len(line.split()), 12)
        self.assertIn("Ser", line)

    def test_proposal_question(self):
        self.assertIn("Bajaraymi? (tasdiq talab qilinadi)", voice(kill_event()))

    def test_info_and_warn(self):
        self.assertIn("Ser", voice(Event(kind="a", severity=Severity.INFO, title="Salom")))
        self.assertIn("Ser", voice(Event(kind="a", severity=Severity.WARN, title="Diqqat")))


if __name__ == "__main__":
    unittest.main()
