"""HTTP/TCP server telemetry. Restart is a proposal only."""
from __future__ import annotations

import json
import logging
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from ..events import Event, Severity
from ..sensor import Sensor

log = logging.getLogger(__name__)

# fetcher(url, timeout_s) -> (status_code, body_text)
Fetcher = Callable[[str, float], "tuple[int, str]"]
# connector(host, port, timeout_s) -> None, raises OSError on failure
Connector = Callable[[str, int, float], None]


def default_fetcher(url: str, timeout_s: float) -> tuple[int, str]:
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):  # 3xx counts as "up"
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-nervous/1"})
    try:
        with opener.open(req, timeout=timeout_s) as r:
            return r.status, r.read(65536).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def default_connector(host: str, port: int, timeout_s: float) -> None:
    socket.create_connection((host, port), timeout=timeout_s).close()


class ServerTelemetrySensor(Sensor):
    name = "server"

    def __init__(
        self,
        targets: list[dict[str, Any]],
        fetcher: Fetcher | None = None,
        connector: Connector | None = None,
        interval_s: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.interval_s = interval_s
        self.targets = targets
        self._fetch = fetcher or default_fetcher
        self._connect = connector or default_connector
        self._clock = clock
        self._down: set[str] = set()
        self._online: dict[str, int] = {}

    def _check(self, t: dict[str, Any]) -> tuple[bool, float, str]:
        timeout = float(t.get("timeout_s", 5))
        start = self._clock()
        try:
            if t.get("type", "http") == "tcp":
                self._connect(str(t["host"]), int(t["port"]), timeout)
                ok, err = True, ""
            else:
                status, _ = self._fetch(str(t["url"]), timeout)
                ok, err = 200 <= status < 400, f"HTTP {status}"
        except Exception as exc:
            ok, err = False, f"{type(exc).__name__}: {exc}"
        return ok, (self._clock() - start) * 1000.0, err

    def poll(self) -> list[Event]:
        out: list[Event] = []
        for t in self.targets:
            name = str(t.get("name") or t.get("url") or t.get("host"))
            ok, ms, err = self._check(t)
            if not ok:
                self._down.add(name)
                out.append(Event(
                    kind="server.down", severity=Severity.CRITICAL,
                    title=f"{name} ishlamayapti", message=err,
                    data={"target": name, "error": err}, dedup_key=f"server.down.{name}",
                    proposed_action={
                        "capability": "server_restart", "args": {"target": name},
                        "label": f"{name} ni qayta ishga tushirish",
                    },
                ))
                continue
            if name in self._down:
                self._down.discard(name)
                out.append(Event(
                    kind="server.recovered", severity=Severity.INFO,
                    title=f"{name} tiklandi", message=f"{ms:.0f} ms",
                    data={"target": name, "latency_ms": round(ms, 1)},
                ))
            slow = float(t.get("slow_ms", 2000))
            if ms > slow:
                out.append(Event(
                    kind="server.slow", severity=Severity.WARN,
                    title=f"{name} sekin", message=f"{ms:.0f} ms (chegara {slow:.0f} ms)",
                    data={"target": name, "latency_ms": round(ms, 1)},
                    dedup_key=f"server.slow.{name}",
                ))
            if t.get("tps_url"):
                out.extend(self._tps(name, t))
        return out

    # EXTENSION POINT: game-server metrics. "tps_url" must return JSON
    # {"tps": float, "online": int}. Add more fields/checks here.
    def _tps(self, name: str, t: dict[str, Any]) -> list[Event]:
        try:
            _, body = self._fetch(str(t["tps_url"]), float(t.get("timeout_s", 5)))
            data = json.loads(body)
            tps, online = float(data["tps"]), int(data["online"])
        except Exception as exc:
            log.debug("tps fetch failed for %s: %s", name, exc)
            return []
        out: list[Event] = []
        if tps < float(t.get("tps_warn", 15)):
            out.append(Event(
                kind="server.tps", severity=Severity.WARN,
                title=f"{name} TPS past", message=f"TPS {tps:.1f}",
                data={"target": name, "tps": tps, "online": online},
                dedup_key=f"server.tps.{name}",
            ))
        prev = self._online.get(name)
        if prev and prev > 0 and (online - prev) / prev > 0.5:
            out.append(Event(
                kind="server.online_spike", severity=Severity.INFO,
                title=f"{name}: o'yinchilar keskin ko'paydi",
                message=f"{prev} -> {online}",
                data={"target": name, "previous": prev, "online": online},
                dedup_key=f"server.online_spike.{name}",
            ))
        self._online[name] = online
        return out
