"""Notification sinks: callables taking an Event."""
from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from .events import Event, Severity
from .persona import voice

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_JSONL = BASE_DIR / "runtime" / "nervous" / "events.jsonl"


class ConsoleSink:
    def __call__(self, event: Event) -> None:
        print(f"[{event.severity.name}] {voice(event)}", flush=True)


class JsonlSink:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else DEFAULT_JSONL
        self._lock = threading.Lock()

    def __call__(self, event: Event) -> None:
        try:
            with self._lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
        except OSError as exc:
            log.warning("jsonl sink write failed: %s", exc)


class TTSSink:
    def __init__(self, min_severity: Severity = Severity.WARN) -> None:
        self.min_severity = min_severity
        self._engine: Any = None
        self._disabled = False
        self._lock = threading.Lock()

    def __call__(self, event: Event) -> None:
        if self._disabled or event.severity < self.min_severity:
            return
        with self._lock:
            try:
                if self._engine is None:
                    import pyttsx3  # lazy
                    self._engine = pyttsx3.init()
                self._engine.say(voice(event))
                self._engine.runAndWait()
            except Exception as exc:
                self._disabled = True
                log.warning("TTS unavailable, disabling TTS sink (%s)", type(exc).__name__)


class TelegramSink:
    def __init__(
        self,
        token: str | None = None,
        chat_id: str | None = None,
        min_severity: Severity = Severity.CRITICAL,
    ) -> None:
        self._token = token or os.environ.get("JARVIS_NERVOUS_TG_TOKEN", "")
        self._chat = chat_id or os.environ.get("JARVIS_NERVOUS_TG_CHAT", "")
        self.min_severity = min_severity

    @property
    def configured(self) -> bool:
        return bool(self._token and self._chat)

    def __call__(self, event: Event) -> None:
        if not self.configured or event.severity < self.min_severity:
            return
        try:
            import requests  # lazy
            requests.post(
                f"https://api.telegram.org/bot{self._token}/sendMessage",
                json={"chat_id": self._chat, "text": f"[{event.severity.name}] {voice(event)}"},
                timeout=10,
            )
        except Exception as exc:
            # exception text may embed the URL (token) - log only the type
            log.warning("telegram send failed (%s)", type(exc).__name__)
