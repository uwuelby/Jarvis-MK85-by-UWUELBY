"""Thread-safe pub/sub bus with cooldown dedup."""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Callable

from .events import Event, Severity

log = logging.getLogger(__name__)

Handler = Callable[[Event], None]


class NervousBus:
    def __init__(
        self,
        cooldown_s: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
        history_size: int = 200,
    ) -> None:
        self.cooldown_s = cooldown_s
        self._clock = clock
        self._lock = threading.RLock()
        self._subs: dict[int, tuple[str, Handler, Severity]] = {}
        self._next_id = 0
        # dedup_key -> (last_published_at, severity at that time)
        self._seen: dict[str, tuple[float, Severity]] = {}
        self._history: deque[Event] = deque(maxlen=history_size)

    def subscribe(
        self, pattern: str, callback: Handler, min_severity: Severity = Severity.INFO
    ) -> Callable[[], None]:
        with self._lock:
            sid = self._next_id
            self._next_id += 1
            self._subs[sid] = (pattern, callback, min_severity)

        def unsubscribe() -> None:
            with self._lock:
                self._subs.pop(sid, None)

        return unsubscribe

    @staticmethod
    def _matches(pattern: str, kind: str) -> bool:
        if pattern == "*":
            return True
        return kind == pattern or kind.startswith(pattern if pattern.endswith(".") else pattern + ".")

    def publish(self, event: Event) -> bool:
        now = self._clock()
        with self._lock:
            key = event.dedup_key
            if key is not None:
                prev = self._seen.get(key)
                if prev is not None:
                    last_t, last_sev = prev
                    if now - last_t < self.cooldown_s and event.severity <= last_sev:
                        return False
                self._seen[key] = (now, event.severity)
            self._history.append(event)
            targets = [
                cb for pat, cb, minsev in self._subs.values()
                if event.severity >= minsev and self._matches(pat, event.kind)
            ]
        for cb in targets:
            try:
                cb(event)
            except Exception:
                log.exception("nervous handler failed for %s", event.kind)
        return True

    def history(self, n: int = 50) -> list[Event]:
        with self._lock:
            items = list(self._history)
        return items[-n:] if n > 0 else []
