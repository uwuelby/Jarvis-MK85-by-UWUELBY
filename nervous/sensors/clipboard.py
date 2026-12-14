"""Clipboard watcher that reacts ONLY to error messages / tracebacks.

Privacy: any clipboard text that does not look like an error is dropped
immediately. It is never stored, logged, hashed or published. Only a sha256
of the last *matched* text is kept, to avoid reporting the same error twice.
"""
from __future__ import annotations

import hashlib
import logging
import re
from typing import Any, Callable

from ..events import Event, Severity
from ..sensor import Sensor

log = logging.getLogger(__name__)

MAX_CHARS = 20000
EXCERPT_CHARS = 1500
MAX_BARE_LINES = 60

_PY_TB = re.compile(r"Traceback \(most recent call last\):")
_PY_FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)', re.M)
_ERR_LINE = re.compile(r"^\s*([A-Za-z_][\w.]*(?:Error|Exception|Warning)?)\s*:\s*(.*)$")
_BARE_ERR = re.compile(r"^\s*([A-Za-z_][\w.]*(?:Error|Exception))\s*:\s*(\S.*)$", re.M)
_JAVA_THREAD = re.compile(
    r'Exception in thread "[^"]*"\s+([\w.$]+(?:Exception|Error))(?::\s*(.*))?')
_JAVA_AT = re.compile(r"^\s*at\s+([\w.$<>]+)\(([\w$]+\.java):(\d+)\)", re.M)
_CS_AT = re.compile(r"^\s*at\s+[\w.<>`+$]+\(.*?\)\s+in\s+(.+?):line\s+(\d+)", re.M)
_JS_AT = re.compile(r"^\s*at\s+(?:.+?\s+\()?([^\s()]+?):(\d+):(\d+)\)?\s*$", re.M)
_JS_ERR = re.compile(r"^\s*(?:Uncaught\s+)?([A-Za-z_]*(?:Error|Exception))\s*:\s*(.*)$", re.M)


def _result(language: str, exc_type: str, message: str, file: str | None,
            line: int | None, frames: int) -> dict[str, Any]:
    return {
        "language": language, "exc_type": exc_type, "message": message.strip(),
        "file": file, "line": line, "frames_count": frames,
    }


def parse_traceback(text: str) -> dict[str, Any] | None:
    """Pure parser. Returns None when the text is not an error/traceback."""
    if not text or len(text) > MAX_CHARS:
        return None

    if _PY_TB.search(text):
        frames = _PY_FRAME.findall(text)
        tail = [ln for ln in text.splitlines() if ln.strip()]
        exc, msg = "Error", ""
        for ln in reversed(tail):
            m = _ERR_LINE.match(ln)
            if m and not ln.startswith((" ", "\t")):
                exc, msg = m.group(1), m.group(2)
                break
        f, ln_no = (frames[-1][0], int(frames[-1][1])) if frames else (None, None)
        return _result("python", exc, msg, f, ln_no, len(frames))

    m = _JAVA_THREAD.search(text)
    if m or _JAVA_AT.search(text):
        ats = _JAVA_AT.findall(text)
        if not m:
            m2 = re.search(r"^\s*([\w.$]+(?:Exception|Error))(?::\s*(.*))?$", text, re.M)
            if not m2:
                return None
            m = m2
        f, ln_no = (ats[0][1], int(ats[0][2])) if ats else (None, None)
        return _result("java", m.group(1), m.group(2) or "", f, ln_no, len(ats))

    cs = _CS_AT.findall(text)
    if cs:
        em = re.search(r"^\s*([\w.]+(?:Exception|Error))\s*:\s*(.*)$", text, re.M)
        exc, msg = (em.group(1), em.group(2)) if em else ("Exception", "")
        return _result("csharp", exc, msg, cs[0][0], int(cs[0][1]), len(cs))

    js = _JS_AT.findall(text)
    jm = _JS_ERR.search(text)
    if js and jm:
        return _result("javascript", jm.group(1), jm.group(2), js[0][0], int(js[0][1]), len(js))

    if text.count("\n") < MAX_BARE_LINES:
        bm = _BARE_ERR.search(text)
        if bm:
            return _result("python", bm.group(1).split(".")[-1], bm.group(2), None, None, 0)
    return None


_PIP_NAMES = {
    "cv2": "opencv-python", "PIL": "Pillow", "yaml": "PyYAML",
    "sklearn": "scikit-learn", "dotenv": "python-dotenv",
    "bs4": "beautifulsoup4", "skimage": "scikit-image", "Crypto": "pycryptodome",
}


def quick_hint(parsed: dict[str, Any]) -> str:
    """Offline hint in Uzbek (Latin) for common errors."""
    exc = str(parsed.get("exc_type") or "").split(".")[-1]
    msg = str(parsed.get("message") or "")
    low = msg.lower()

    if exc in ("ModuleNotFoundError", "ImportError"):
        m = re.search(r"No module named ['\"]?([\w.\-]+)", msg)
        if m:
            top = m.group(1).split(".")[0]
            pkg = _PIP_NAMES.get(top, top)
            extra = f" (import nomi '{top}', paket nomi '{pkg}')" if pkg != top else ""
            return f"'{top}' moduli topilmadi. O'rnating: pip install {pkg}{extra}"
        return "Import xatosi. Paket o'rnatilganini va to'g'ri virtual muhit ishlatilayotganini tekshiring."
    if exc == "KeyError":
        return f"Lug'atda {msg or 'bunday'} kalit yo'q. dict.get() ishlating yoki kalit mavjudligini tekshiring."
    if exc == "AttributeError":
        if "nonetype" in low:
            return "Obyekt None bo'lib qolgan. Funksiya qiymat qaytarganini va None tekshiruvini qo'shing."
        return "Obyektda bunday atribut yo'q. Nomi va obyekt turini tekshiring."
    if exc == "TypeError":
        if "argument" in low:
            return "Funksiyaga argumentlar soni yoki turi noto'g'ri. Imzoni tekshiring."
        return "Tur mos kelmayapti. O'zgaruvchilar turini (str/int/None) tekshiring."
    if exc in ("IndentationError", "TabError"):
        return "Indent xatosi. Tab va bo'sh joyni aralashtirmang, 4 ta bo'sh joy ishlating."
    if exc == "SyntaxError":
        return "Sintaksis xatosi. Ko'rsatilgan qator va undan oldingi qatorda qavs, ikki nuqta yoki qo'shtirnoqni tekshiring."
    if exc in ("UnicodeDecodeError", "UnicodeEncodeError"):
        return "Kodlash xatosi. Faylni oching: open(..., encoding=\"utf-8\")."
    if exc == "FileNotFoundError":
        return "Fayl yoki papka topilmadi. Yo'l va joriy ishchi papkani tekshiring."
    if exc == "PermissionError":
        return "Ruxsat yo'q. Fayl boshqa dasturda ochiq emasligini yoki administrator huquqi kerakligini tekshiring."
    if exc in ("ConnectionRefusedError", "ConnectionError"):
        return "Ulanish rad etildi. Server ishlayotganini, port va manzilni tekshiring."
    if exc == "RecursionError":
        return "Rekursiya chegarasi oshdi. To'xtash shartini tekshiring yoki siklga o'ting."
    if exc == "ZeroDivisionError":
        return "Nolga bo'lish. Bo'luvchi 0 emasligini oldindan tekshiring."
    if exc == "IndexError":
        return "Indeks ro'yxat chegarasidan tashqarida. len() bilan tekshiring."
    if exc == "ValueError":
        return "Qiymat mos emas. Kiruvchi ma'lumot formati va turini tekshiring."
    if exc in ("TimeoutError", "ReadTimeout", "ConnectTimeout"):
        return "Vaqt tugadi. Tarmoqni tekshiring yoki timeout qiymatini oshiring."
    if exc == "JSONDecodeError":
        return "JSON noto'g'ri. Matn bo'sh emasligini va to'g'ri formatda ekanini tekshiring."
    return f"{exc or 'Xato'}: xabar va oxirgi qator raqamini o'qing; kerak bo'lsa to'liq traceback'ni yuboring."


Analyzer = Callable[[dict[str, Any], str], str]


class ClipboardTracebackSensor(Sensor):
    name = "clipboard"

    def __init__(
        self,
        reader: Callable[[], str] | None = None,
        interval_s: float = 1.5,
        analyzer: Analyzer | None = None,
    ) -> None:
        self.interval_s = interval_s
        self._reader = reader or self._default_reader
        self._analyzer = analyzer
        self._last_hash: str | None = None

    @staticmethod
    def _default_reader() -> str:
        try:
            import pyperclip  # lazy
            return pyperclip.paste() or ""
        except Exception:
            return ""

    def _hint(self, parsed: dict[str, Any], excerpt: str) -> str:
        if self._analyzer:
            try:
                out = self._analyzer(parsed, excerpt)
                if out:
                    return str(out)
            except Exception as exc:
                log.debug("analyzer failed, using quick_hint: %s", type(exc).__name__)
        return quick_hint(parsed)

    def poll(self) -> list[Event]:
        try:
            text = self._reader()
        except Exception:
            return []
        if not isinstance(text, str) or not text:
            return []
        parsed = parse_traceback(text)
        if parsed is None:
            return []  # privacy: non-matching content is discarded here
        digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()
        if digest == self._last_hash:
            return []
        self._last_hash = digest
        excerpt = text[-EXCERPT_CHARS:]
        hint = self._hint(parsed, excerpt)
        title = f"{parsed['exc_type']}"
        return [Event(
            kind="clipboard.traceback", severity=Severity.INFO,
            title=title, message=parsed["message"] or title,
            data={**parsed, "excerpt": excerpt, "hint": hint},
            source=self.name,
            proposed_action={
                "capability": "nervous:analyze_traceback",
                "args": {"exc_type": parsed["exc_type"], "message": parsed["message"][:300]},
                "label": "Xatoni tahlil qilish",
            },
        )]
