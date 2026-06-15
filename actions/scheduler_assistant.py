from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from actions.security_events import log_security_event

BASE_DIR = Path(__file__).resolve().parents[1]
PLANNER_DIR = BASE_DIR / "runtime"
PLANNER_PATH = PLANNER_DIR / "scheduler.json"
_LOCK = threading.Lock()

VALID_CATEGORIES = {"meeting", "trip", "errand", "personal", "work", "reminder"}
PRIORITY_ORDER = {"critical": 0, "high": 1, "normal": 2, "low": 3}


def _utc_now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load() -> dict:
    if not PLANNER_PATH.exists():
        return {"next_id": 1, "events": []}
    try:
        data = json.loads(PLANNER_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("events"), list):
            data.setdefault("next_id", 1)
            return data
    except Exception:
        pass
    return {"next_id": 1, "events": []}


def _save(data: dict) -> None:
    try:
        PLANNER_DIR.mkdir(parents=True, exist_ok=True)
        PLANNER_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _resolve_date(raw: str) -> str:
    raw = (raw or "").strip().lower()
    today = datetime.now().date()
    if raw in ("", "today", "сегодня", "bugun"):
        return today.isoformat()
    if raw in ("tomorrow", "завтра", "ertaga"):
        return (today + timedelta(days=1)).isoformat()
    if raw in ("yesterday", "вчера", "kecha"):
        return (today - timedelta(days=1)).isoformat()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return today.isoformat()


def _parse_time(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    for fmt in ("%H:%M", "%H.%M", "%H%M"):
        try:
            return datetime.strptime(raw, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return ""


def _event_start(event: dict) -> datetime | None:
    date = event.get("date")
    time = event.get("time")
    if not date or not time:
        return None
    try:
        return datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _sort_key(event: dict):
    start = _event_start(event)
    date = event.get("date") or "9999-12-31"
    time = event.get("time") or "99:99"
    return (date, time, PRIORITY_ORDER.get(event.get("priority", "normal"), 2), start is None)


def _format_event(event: dict) -> str:
    time = event.get("time") or "весь день"
    title = event.get("title", "(без названия)")
    parts = [f"#{event['id']} [{event.get('date')}] {time} — {title}"]
    if event.get("location"):
        parts.append(f"@ {event['location']}")
    category = event.get("category")
    if category and category != "meeting":
        parts.append(f"({category})")
    if event.get("priority") and event["priority"] != "normal":
        parts.append(f"!{event['priority']}")
    if event.get("status") == "done":
        parts.append("[выполнено]")
    if event.get("notes"):
        parts.append(f"— {str(event['notes'])[:80]}")
    return " ".join(parts)


def _detect_conflicts(events: list[dict]) -> list[tuple[dict, dict]]:
    timed = []
    for event in events:
        if event.get("status") == "done":
            continue
        start = _event_start(event)
        if not start:
            continue
        duration = int(event.get("duration_min", 60) or 60)
        timed.append((start, start + timedelta(minutes=duration), event))
    timed.sort(key=lambda item: item[0])
    conflicts = []
    for i in range(len(timed)):
        for j in range(i + 1, len(timed)):
            if timed[j][0] >= timed[i][1]:
                break
            conflicts.append((timed[i][2], timed[j][2]))
    return conflicts


def _add_event(data: dict, params: dict) -> str:
    title = str(params.get("title") or params.get("description") or "").strip()
    if not title:
        return "Укажите название события (title)."
    date = _resolve_date(str(params.get("date", "")))
    time = _parse_time(str(params.get("time", "")))
    category = str(params.get("category", "meeting")).strip().lower()
    if category not in VALID_CATEGORIES:
        category = "meeting"
    priority = str(params.get("priority", "normal")).strip().lower()
    if priority not in PRIORITY_ORDER:
        priority = "normal"
    try:
        duration = int(params.get("duration_min", 60) or 60)
    except (ValueError, TypeError):
        duration = 60

    event = {
        "id": data["next_id"],
        "title": title,
        "date": date,
        "time": time,
        "duration_min": duration,
        "location": str(params.get("location", "")).strip(),
        "category": category,
        "priority": priority,
        "notes": str(params.get("notes", "")).strip(),
        "status": "planned",
        "created": _utc_now_iso(),
    }
    data["next_id"] += 1
    data["events"].append(event)
    _save(data)

    log_security_event(
        "schedule_add",
        f"{date} {time or 'весь день'} — {title}",
        severity="INFO",
        source="daily_planner",
        category="automation",
        metadata={"category": category, "priority": priority},
    )

    result = f"Запланировано: {_format_event(event)}."
    same_day = [e for e in data["events"] if e.get("date") == date and e.get("status") != "done"]
    for a, b in _detect_conflicts(same_day):
        if event["id"] in (a["id"], b["id"]):
            other = b if a["id"] == event["id"] else a
            result += f"\nВнимание: пересечение по времени с #{other['id']} «{other.get('title')}» в {other.get('time')}."
            break
    return result


def _agenda(data: dict, params: dict) -> str:
    date = _resolve_date(str(params.get("date", "")))
    events = [e for e in data["events"] if e.get("date") == date]
    events.sort(key=_sort_key)
    if not events:
        return f"На {date} в расписании пусто."
    lines = [f"Повестка на {date}:"]
    for event in events:
        lines.append(_format_event(event))
    conflicts = _detect_conflicts(events)
    if conflicts:
        lines.append("Конфликты по времени:")
        for a, b in conflicts:
            lines.append(f"- #{a['id']} «{a.get('title')}» <-> #{b['id']} «{b.get('title')}»")
    return "\n".join(lines)


def _upcoming(data: dict, params: dict) -> str:
    now = datetime.now()
    try:
        limit = int(params.get("limit", 5) or 5)
    except (ValueError, TypeError):
        limit = 5
    future = []
    for event in data["events"]:
        if event.get("status") == "done":
            continue
        start = _event_start(event)
        if start and start >= now:
            future.append((start, event))
    future.sort(key=lambda item: item[0])
    if not future:
        return "Ближайших событий с точным временем нет."
    lines = ["Ближайшие события:"]
    for start, event in future[:limit]:
        delta = start - now
        hours = int(delta.total_seconds() // 3600)
        minutes = int((delta.total_seconds() % 3600) // 60)
        countdown = f"через {hours}ч {minutes}м" if hours else f"через {minutes}м"
        lines.append(f"{_format_event(event)} ({countdown})")
    return "\n".join(lines)


def _next(data: dict) -> str:
    result = _upcoming(data, {"limit": 1})
    if result.startswith("Ближайшие"):
        return result.replace("Ближайшие события:", "Следующее событие:")
    return result


def _complete(data: dict, params: dict) -> str:
    event_id = params.get("event_id") or params.get("id")
    try:
        event_id = int(event_id)
    except (ValueError, TypeError):
        return "Укажите числовой event_id для завершения."
    for event in data["events"]:
        if event["id"] == event_id:
            event["status"] = "done"
            _save(data)
            return f"Событие #{event_id} «{event.get('title')}» отмечено выполненным."
    return f"Событие #{event_id} не найдено."


def _remove(data: dict, params: dict) -> str:
    event_id = params.get("event_id") or params.get("id")
    try:
        event_id = int(event_id)
    except (ValueError, TypeError):
        return "Укажите числовой event_id для удаления."
    before = len(data["events"])
    data["events"] = [e for e in data["events"] if e["id"] != event_id]
    if len(data["events"]) == before:
        return f"Событие #{event_id} не найдено."
    _save(data)
    return f"Событие #{event_id} удалено из расписания."


def _conflicts(data: dict, params: dict) -> str:
    date = str(params.get("date", "")).strip()
    events = data["events"]
    if date:
        resolved = _resolve_date(date)
        events = [e for e in events if e.get("date") == resolved]
    conflicts = _detect_conflicts(events)
    if not conflicts:
        return "Конфликтов в расписании не найдено."
    lines = ["Найдены пересечения по времени:"]
    for a, b in conflicts:
        lines.append(
            f"- [{a.get('date')}] #{a['id']} «{a.get('title')}» {a.get('time')} <-> "
            f"#{b['id']} «{b.get('title')}» {b.get('time')}"
        )
    return "\n".join(lines)


def _status(data: dict) -> str:
    active = [e for e in data["events"] if e.get("status") != "done"]
    today = datetime.now().date().isoformat()
    today_count = len([e for e in active if e.get("date") == today])
    by_category: dict[str, int] = {}
    for event in active:
        by_category[event.get("category", "meeting")] = by_category.get(event.get("category", "meeting"), 0) + 1
    cat_summary = ", ".join(f"{k}={v}" for k, v in sorted(by_category.items())) or "нет"
    return (
        "Daily Planner активен. "
        f"Всего активных событий: {len(active)}, сегодня: {today_count}. "
        f"По категориям: {cat_summary}."
    )


def daily_planner_action(parameters: dict | None = None, **kwargs: Any) -> str:
    if not isinstance(parameters, dict):
        parameters = {}
    if kwargs:
        parameters = {**kwargs, **parameters}

    action = str(parameters.get("action", "agenda")).strip().lower()

    with _LOCK:
        data = _load()

        if action in ("add", "schedule", "plan", "create"):
            return _add_event(data, parameters)
        if action in ("trip", "travel"):
            parameters.setdefault("category", "trip")
            return _add_event(data, parameters)
        if action in ("errand", "task", "personal"):
            parameters.setdefault("category", "errand")
            return _add_event(data, parameters)
        if action in ("agenda", "list", "day", "today"):
            return _agenda(data, parameters)
        if action in ("upcoming", "soon"):
            return _upcoming(data, parameters)
        if action == "next":
            return _next(data)
        if action in ("complete", "done", "finish"):
            return _complete(data, parameters)
        if action in ("remove", "cancel", "delete"):
            return _remove(data, parameters)
        if action == "conflicts":
            return _conflicts(data, parameters)
        if action == "status":
            return _status(data)

    return (
        "Неизвестное действие daily_planner. Используйте add, agenda, upcoming, next, "
        "trip, errand, complete, remove, conflicts или status."
    )
