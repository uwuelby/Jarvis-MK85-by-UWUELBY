"""Sensor base class and the background scheduler."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Sequence

from .bus import NervousBus
from .events import Event, Severity

log = logging.getLogger(__name__)


class Sensor:
    name: str = "sensor"
    interval_s: float = 10.0

    def poll(self) -> list[Event]:
        raise NotImplementedError


class SensorRunner:
    def __init__(
        self,
        bus: NervousBus,
        sensors: Sequence[Sensor],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.bus = bus
        self.sensors = list(sensors)
        self._clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._next_due: dict[int, float] = {}

    def _poll_sensor(self, sensor: Sensor) -> list[Event]:
        published: list[Event] = []
        try:
            events = sensor.poll() or []
        except Exception as exc:
            log.warning("sensor %s failed: %s", sensor.name, exc)
            events = [Event(
                kind="sensor.error",
                severity=Severity.WARN,
                title=f"Sensor xatosi: {sensor.name}",
                message=f"{type(exc).__name__}: {exc}",
                source=sensor.name,
                dedup_key=f"sensor.error.{sensor.name}",
            )]
        for ev in events:
            if not ev.source:
                ev.source = sensor.name
            if self.bus.publish(ev):
                published.append(ev)
        return published

    def run_once(self) -> list[Event]:
        out: list[Event] = []
        for s in self.sensors:
            out.extend(self._poll_sensor(s))
        return out

    def _loop(self) -> None:
        while not self._stop.is_set():
            now = self._clock()
            for s in self.sensors:
                if self._stop.is_set():
                    break
                due = self._next_due.get(id(s), 0.0)
                if now >= due:
                    self._poll_sensor(s)
                    self._next_due[id(s)] = self._clock() + max(0.05, s.interval_s)
            if self._next_due:
                wait = min(self._next_due.values()) - self._clock()
            else:
                wait = 1.0
            self._stop.wait(min(max(wait, 0.05), 1.0))

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="nervous-runner", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
            self._thread = None
