from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from actions.security_events import log_security_event, read_security_events, summarize_security_events

BASE_DIR = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = BASE_DIR / "runtime"
SNAPSHOT_PATH = SNAPSHOT_DIR / "context_snapshots.jsonl"
_LOCK = threading.Lock()


def _system_section() -> str:
    try:
        import psutil

        cpu = psutil.cpu_percent(interval=0.2)
        mem = psutil.virtual_memory().percent
        try:
            import os

            root = "C:\\" if os.name == "nt" else "/"
            disk = psutil.disk_usage(root).percent
        except Exception:
            disk = -1
        disk_text = f"{disk:.0f}%" if disk >= 0 else "n/a"
        flags = []
        if cpu >= 85:
            flags.append("CPU высокий")
        if mem >= 85:
            flags.append("RAM высокий")
        if disk >= 90:
            flags.append("диск почти полон")
        flag_text = f" | внимание: {', '.join(flags)}" if flags else ""
        return f"Система: CPU {cpu:.0f}%, RAM {mem:.0f}%, диск {disk_text}{flag_text}."
    except Exception:
        return "Система: метрики недоступны (нет psutil)."


def _schedule_section() -> str:
    try:
        from actions.scheduler_assistant import daily_planner_action

        nxt = daily_planner_action({"action": "next"})
        nxt = nxt.replace("\n", " ").strip()
        return f"Расписание: {nxt}"
    except Exception:
        return "Расписание: модуль недоступен."


def _tasks_section() -> str:
    try:
        from memory.persistent_memory import get_memory

        pending = get_memory().get_pending_tasks()
        if not pending:
            return "Задачи: активных задач нет."
        top = "; ".join(f"#{t['id']} {t['task'][:40]}" for t in pending[:3])
        return f"Задачи: {len(pending)} в ожидании. Топ: {top}"
    except Exception:
        return "Задачи: модуль недоступен."


def _events_section() -> str:
    try:
        summary = summarize_security_events(40)
        return "События:\n" + summary
    except Exception:
        return "События: журнал недоступен."


def _memory_section() -> str:
    try:
        from memory.memory_layers import get_short_term

        recent = get_short_term()
        return f"Контекст диалога: {len(recent)} недавних реплик в краткосрочной памяти."
    except Exception:
        return "Контекст диалога: недоступен."


def _collect_briefing() -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sections = [
        f"Сводка Jarvis на {timestamp}",
        _system_section(),
        _schedule_section(),
        _tasks_section(),
        _memory_section(),
        _events_section(),
    ]
    high = [e for e in read_security_events(limit=60) if e.get("severity") in {"HIGH", "CRITICAL"}]
    if high:
        sections.append(f"Приоритет: {len(high)} событий высокого риска требуют внимания.")
    else:
        sections.append("Приоритет: критичных событий нет, обстановка спокойная.")
    return "\n".join(sections)


def _save_snapshot(label: str, briefing: str) -> str:
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "label": label or "snapshot",
        "briefing": briefing,
    }
    try:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            with open(SNAPSHOT_PATH, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as exc:
        return f"Не удалось сохранить снимок контекста: {exc}"
    log_security_event(
        "context_snapshot",
        label or "snapshot",
        severity="INFO",
        source="context_core",
        category="automation",
    )
    return f"Снимок контекста «{entry['label']}» сохранён ({entry['timestamp']})."


def _read_snapshots(limit: int = 10) -> list[dict]:
    if not SNAPSHOT_PATH.exists():
        return []
    try:
        lines = SNAPSHOT_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    snapshots = []
    for line in reversed(lines):
        if len(snapshots) >= limit:
            break
        try:
            snapshots.append(json.loads(line))
        except Exception:
            continue
    return list(reversed(snapshots))


def context_core_action(parameters: dict | None = None, **kwargs: Any) -> str:
    if not isinstance(parameters, dict):
        parameters = {}
    if kwargs:
        parameters = {**kwargs, **parameters}

    action = str(parameters.get("action", "briefing")).strip().lower()

    if action in ("briefing", "brief", "sync", "context", "summary", "report"):
        return _collect_briefing()

    if action in ("snapshot", "save", "log_moment"):
        label = str(parameters.get("label", "")).strip()
        return _save_snapshot(label, _collect_briefing())

    if action in ("history", "snapshots"):
        try:
            limit = int(parameters.get("limit", 5) or 5)
        except (ValueError, TypeError):
            limit = 5
        snapshots = _read_snapshots(limit)
        if not snapshots:
            return "Снимки контекста ещё не сохранялись."
        lines = [f"Последние {len(snapshots)} снимков контекста:"]
        for snap in snapshots:
            lines.append(f"- [{snap.get('timestamp')}] {snap.get('label')}")
        return "\n".join(lines)

    if action == "status":
        high = [e for e in read_security_events(limit=60) if e.get("severity") in {"HIGH", "CRITICAL"}]
        return (
            "Context Core активен: объединяет систему, расписание, задачи, память и события. "
            f"Критичных событий: {len(high)}."
        )

    return "Неизвестное действие context_sync. Используйте briefing, snapshot, history или status."
