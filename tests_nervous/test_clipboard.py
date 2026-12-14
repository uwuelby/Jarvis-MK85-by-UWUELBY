import unittest

from nervous.bus import NervousBus
from nervous.events import Severity
from nervous.sensor import SensorRunner
from nervous.sensors.clipboard import ClipboardTracebackSensor, parse_traceback, quick_hint

PY_TB = '''Traceback (most recent call last):
  File "app.py", line 10, in <module>
    import cv2
  File "lib/x.py", line 3, in load
    import cv2
ModuleNotFoundError: No module named 'cv2'
'''

JS_TB = '''TypeError: Cannot read properties of undefined (reading 'x')
    at render (/app/src/ui.js:42:13)
    at main (/app/src/index.js:7:3)
'''

JAVA_TB = '''Exception in thread "main" java.lang.NullPointerException: boom
	at com.acme.Main.run(Main.java:21)
	at com.acme.Main.main(Main.java:9)
'''

CS_TB = '''System.InvalidOperationException: bad state
   at Acme.Svc.Do(Int32 x) in C:\\src\\Svc.cs:line 55
   at Acme.Program.Main() in C:\\src\\Program.cs:line 10
'''

SECRET = "my password is hunter2 and card 4111 1111 1111 1111"


class Reader:
    def __init__(self, text=""):
        self.text = text

    def __call__(self):
        return self.text


class ParseTests(unittest.TestCase):
    def test_python(self):
        p = parse_traceback(PY_TB)
        self.assertEqual(p["language"], "python")
        self.assertEqual(p["exc_type"], "ModuleNotFoundError")
        self.assertEqual(p["frames_count"], 2)
        self.assertEqual((p["file"], p["line"]), ("lib/x.py", 3))

    def test_js(self):
        p = parse_traceback(JS_TB)
        self.assertEqual(p["language"], "javascript")
        self.assertEqual(p["exc_type"], "TypeError")
        self.assertEqual(p["line"], 42)
        self.assertEqual(p["frames_count"], 2)

    def test_java(self):
        p = parse_traceback(JAVA_TB)
        self.assertEqual(p["language"], "java")
        self.assertTrue(p["exc_type"].endswith("NullPointerException"))
        self.assertEqual((p["file"], p["line"]), ("Main.java", 21))

    def test_csharp(self):
        p = parse_traceback(CS_TB)
        self.assertEqual(p["language"], "csharp")
        self.assertEqual(p["line"], 55)

    def test_bare_error_line(self):
        p = parse_traceback("KeyError: 'name'")
        self.assertEqual(p["exc_type"], "KeyError")

    def test_non_matching(self):
        for t in (SECRET, "hello world", "", "Note: remember milk", "x" * 20001,
                  "Traceback (most recent call last):\n" + "x" * 20000):
            self.assertIsNone(parse_traceback(t))


class HintTests(unittest.TestCase):
    def test_cv2(self):
        h = quick_hint(parse_traceback(PY_TB))
        self.assertIn("pip install opencv-python", h)

    def test_other_mappings(self):
        for mod, pkg in (("PIL", "Pillow"), ("yaml", "PyYAML"), ("sklearn", "scikit-learn"),
                         ("dotenv", "python-dotenv"), ("requests", "requests")):
            h = quick_hint({"exc_type": "ModuleNotFoundError", "message": f"No module named '{mod}'"})
            self.assertIn(f"pip install {pkg}", h)

    def test_various(self):
        for exc in ("KeyError", "TypeError", "IndentationError", "SyntaxError", "UnicodeDecodeError",
                    "FileNotFoundError", "PermissionError", "ConnectionRefusedError", "RecursionError",
                    "ZeroDivisionError", "IndexError", "ValueError", "TimeoutError",
                    "JSONDecodeError", "WeirdError"):
            self.assertTrue(quick_hint({"exc_type": exc, "message": "m"}))
        self.assertIn("utf-8", quick_hint({"exc_type": "UnicodeDecodeError", "message": ""}))
        self.assertIn("None", quick_hint({"exc_type": "AttributeError",
                                          "message": "'NoneType' object has no attribute 'x'"}))


class SensorTests(unittest.TestCase):
    def test_emits_once_for_same_content(self):
        r = Reader(PY_TB)
        s = ClipboardTracebackSensor(reader=r)
        first = s.poll()
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0].kind, "clipboard.traceback")
        self.assertEqual(first[0].severity, Severity.INFO)
        self.assertEqual(first[0].proposed_action["capability"], "nervous:analyze_traceback")
        self.assertIn("opencv-python", first[0].data["hint"])
        self.assertEqual(s.poll(), [])
        r.text = JS_TB
        self.assertEqual(len(s.poll()), 1)

    def test_excerpt_limited(self):
        s = ClipboardTracebackSensor(reader=Reader("a\n" * 5000 + PY_TB))
        self.assertLessEqual(len(s.poll()[0].data["excerpt"]), 1500)

    def test_privacy_non_matching_never_leaks(self):
        r = Reader(SECRET)
        bus = NervousBus()
        seen = []
        bus.subscribe("*", seen.append)
        s = ClipboardTracebackSensor(reader=r)
        runner = SensorRunner(bus, [s])
        self.assertEqual(runner.run_once(), [])
        dump = repr(vars(s)) + repr([e.to_dict() for e in bus.history(200)])
        self.assertNotIn("hunter2", dump)
        self.assertNotIn("4111", dump)
        self.assertEqual(seen, [])
        self.assertIsNone(s._last_hash)

    def test_privacy_no_text_retained_after_match(self):
        s = ClipboardTracebackSensor(reader=Reader(PY_TB))
        s.poll()
        for v in vars(s).values():
            self.assertNotEqual(v, PY_TB)
        self.assertEqual(len(s._last_hash), 64)

    def test_reader_error_and_pyperclip_absent(self):
        def bad():
            raise OSError("x")
        self.assertEqual(ClipboardTracebackSensor(reader=bad).poll(), [])

    def test_analyzer_and_fallback(self):
        s = ClipboardTracebackSensor(reader=Reader(PY_TB), analyzer=lambda p, e: "LLM says hi")
        self.assertEqual(s.poll()[0].data["hint"], "LLM says hi")

        def boom(p, e):
            raise RuntimeError("no")
        s = ClipboardTracebackSensor(reader=Reader(PY_TB), analyzer=boom)
        self.assertIn("opencv-python", s.poll()[0].data["hint"])


if __name__ == "__main__":
    unittest.main()
