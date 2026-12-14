"""RAM / CPU / disk / battery watchdog. Proposals only, never kills anything."""
from __future__ import annotations

import logging
import os
from typing import Any

from ..events import Event, Severity
from ..sensor import Sensor

log = logging.getLogger(__name__)

DEFAULT_THRESHOLDS: dict[str, float] = {
    "ram_warn": 85.0,
    "ram_critical": 95.0,
    "cpu_warn": 90.0,
    "cpu_sustained_polls": 3,
    "disk_free_warn": 10.0,
    "disk_free_critical": 5.0,
    "battery_warn": 20.0,
    "battery_critical": 10.0,
}

PROTECTED_NAMES = frozenset(n.lower() for n in (
    "System", "System Idle Process", "Idle", "Registry", "Memory Compression",
    "svchost.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
    "lsass.exe", "smss.exe", "explorer.exe", "dwm.exe", "fontdrvhost.exe",
))


def _mb(n: int | float) -> float:
    return round(n / (1024 * 1024), 1)


class HardwareSensor(Sensor):
    name = "hardware"

    def __init__(
        self,
        psutil_module: Any = None,
        thresholds: dict[str, float] | None = None,
        interval_s: float = 10.0,
        disk_path: str | None = None,
    ) -> None:
        self.interval_s = interval_s
        self._psutil = psutil_module
        self.t = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
        self._cpu_hot = 0
        self._disk_path = disk_path

    def _ps(self) -> Any:
        if self._psutil is None:
            import psutil  # lazy
            self._psutil = psutil
        return self._psutil

    # --- helpers -----------------------------------------------------
    def top_processes(self, limit: int = 5) -> list[dict[str, Any]]:
        ps = self._ps()
        denied = tuple(
            c for c in (getattr(ps, "AccessDenied", None), getattr(ps, "NoSuchProcess", None),
                        getattr(ps, "ZombieProcess", None)) if c
        ) or (Exception,)
        rows: list[dict[str, Any]] = []
        for p in ps.process_iter():
            try:
                name = p.name()
                rss = p.memory_info().rss
                rows.append({"name": name or "?", "pid": p.pid, "rss_mb": _mb(rss)})
            except denied:
                continue
            except Exception:
                continue
        rows.sort(key=lambda r: r["rss_mb"], reverse=True)
        return rows[:limit]

    @staticmethod
    def _is_candidate(row: dict[str, Any]) -> bool:
        return (
            str(row["name"]).lower() not in PROTECTED_NAMES
            and row["pid"] not in (0, 4, os.getpid())
        )

    def _ram(self) -> list[Event]:
        pct = float(self._ps().virtual_memory().percent)
        if pct < self.t["ram_warn"]:
            return []
        sev = Severity.CRITICAL if pct >= self.t["ram_critical"] else Severity.WARN
        top = self.top_processes(5)
        ev = Event(
            kind="hardware.ram", severity=sev,
            title=f"RAM {pct:.0f}%",
            message=f"Operativ xotira {pct:.0f}% band.",
            data={"percent": pct, "top_processes": top},
            dedup_key="hardware.ram",
        )
        cand = next((r for r in top if self._is_candidate(r)), None)
        if cand:
            ev.proposed_action = {
                "capability": "process_kill",
                "args": {"pids": [cand["pid"]], "names": [cand["name"]]},
                "label": f"{cand['name']} (PID {cand['pid']}, {cand['rss_mb']} MB) ni yopish",
            }
        return [ev]

    def _cpu(self) -> list[Event]:
        pct = float(self._ps().cpu_percent(interval=None))
        if pct >= self.t["cpu_warn"]:
            self._cpu_hot += 1
        else:
            self._cpu_hot = 0
        if self._cpu_hot >= int(self.t["cpu_sustained_polls"]):
            return [Event(
                kind="hardware.cpu", severity=Severity.WARN,
                title=f"CPU {pct:.0f}%",
                message=f"Protsessor {self._cpu_hot} ketma-ket o'lchovda yuqori.",
                data={"percent": pct, "polls": self._cpu_hot},
                dedup_key="hardware.cpu",
            )]
        return []

    def _disk(self) -> list[Event]:
        path = self._disk_path or os.environ.get("SystemDrive", "C:") + os.sep
        if os.name != "nt" and not self._disk_path:
            path = "/"
        u = self._ps().disk_usage(path)
        free_pct = 100.0 - float(u.percent)
        if free_pct >= self.t["disk_free_warn"]:
            return []
        sev = Severity.CRITICAL if free_pct < self.t["disk_free_critical"] else Severity.WARN
        return [Event(
            kind="hardware.disk", severity=sev,
            title=f"Disk to'lmoqda ({free_pct:.0f}% bo'sh)",
            message=f"{path} da {free_pct:.1f}% bo'sh joy qoldi.",
            data={"free_percent": round(free_pct, 1), "path": path},
            dedup_key="hardware.disk",
        )]

    def _battery(self) -> list[Event]:
        fn = getattr(self._ps(), "sensors_battery", None)
        if not fn:
            return []
        b = fn()
        if b is None or b.power_plugged:
            return []
        pct = float(b.percent)
        if pct >= self.t["battery_warn"]:
            return []
        sev = Severity.CRITICAL if pct < self.t["battery_critical"] else Severity.WARN
        return [Event(
            kind="hardware.battery", severity=sev,
            title=f"Batareya {pct:.0f}%",
            message="Quvvat manbaiga ulanmagan.",
            data={"percent": pct},
            dedup_key="hardware.battery",
        )]

    def _temperature(self) -> list[Event]:
        # TODO: psutil.sensors_temperatures does not exist on Windows; real
        # temps need LibreHardwareMonitor / WMI. Skipped silently there.
        if not hasattr(self._ps(), "sensors_temperatures"):
            return []
        return []

    def poll(self) -> list[Event]:
        out: list[Event] = []
        for fn in (self._ram, self._cpu, self._disk, self._battery, self._temperature):
            try:
                out.extend(fn())
            except Exception as exc:
                log.debug("hardware check %s failed: %s", fn.__name__, exc)
        return out
