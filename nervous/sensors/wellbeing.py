"""Owner wellbeing sensors: late-night work and long focus sessions."""
from __future__ import annotations

import logging
import time
from typing import Callable

from ..events import Event, Severity
from ..sensor import Sensor

log = logging.getLogger(__name__)

IDLE_LIMIT_S = 5 * 60


def default_idle_reader() -> float:
    """Seconds since last user input (Windows only; 0 elsewhere)."""
    try:
        import ctypes
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        k32 = ctypes.windll.kernel32
        k32.GetTickCount64.restype = ctypes.c_ulonglong
        tick = int(k32.GetTickCount64()) & 0xFFFFFFFF  # dwTime wraps at 32 bits
        return max(0.0, ((tick - info.dwTime) & 0xFFFFFFFF) / 1000.0)
    except Exception:
        return 0.0


class NightOwlSensor(Sensor):
    name = "night_owl"

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        idle_reader: Callable[[], float] | None = None,
        interval_s: float = 60.0,
        repeat_min: float = 60.0,
    ) -> None:
        self.interval_s = interval_s
        self._clock = clock or time.time
        self._idle = idle_reader or default_idle_reader
        self._repeat_s = repeat_min * 60
        self._last_emit: float | None = None

    def poll(self) -> list[Event]:
        now = self._clock()
        hour = time.localtime(now).tm_hour
        if not (2 <= hour < 5) or self._idle() >= IDLE_LIMIT_S:
            return []
        if self._last_emit is not None and now - self._last_emit < self._repeat_s:
            return []
        self._last_emit = now
        return [Event(
            kind="wellbeing.night", severity=Severity.WARN,
            title="Kech tun", message="Soat 02:00-05:00 oralig'ida ishlayapsiz.",
            data={"hour": hour}, dedup_key="wellbeing.night",
        )]


class FocusSessionSensor(Sensor):
    name = "focus_session"

    def __init__(
        self,
        clock: Callable[[], float] | None = None,
        idle_reader: Callable[[], float] | None = None,
        interval_s: float = 60.0,
        break_after_min: float = 120.0,
    ) -> None:
        self.interval_s = interval_s
        self._clock = clock or time.time
        self._idle = idle_reader or default_idle_reader
        self._break_after_s = break_after_min * 60
        self._start: float | None = None
        self._notified = False

    def poll(self) -> list[Event]:
        now = self._clock()
        if self._idle() >= IDLE_LIMIT_S:
            self._start, self._notified = None, False
            return []
        if self._start is None:
            self._start = now
        if self._notified or now - self._start < self._break_after_s:
            return []
        self._notified = True
        mins = int((now - self._start) / 60)
        return [Event(
            kind="wellbeing.break", severity=Severity.INFO,
            title="Tanaffus vaqti", message="5 daqiqa tanaffus qiling.",
            data={"active_minutes": mins}, dedup_key="wellbeing.break",
        )]
