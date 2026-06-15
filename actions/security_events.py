from __future__ import annotations

import json
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
EVENT_DIR = BASE_DIR / "runtime"
EVENT_LOG = EVENT_DIR / "security_events.jsonl"
_LOCK = threading.Lock()

SEVERITY_ORDER = {
    "CRITICAL": 4,
    "HIGH": 3,
    "MEDIUM": 2,
    "LOW": 1,
    "INFO": 0,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_severity(severity: str) -> str:
    normalized = str(severity or "INFO").upper().strip()
    return normalized if normalized in SEVERITY_ORDER else "INFO"


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


def log_security_event(
    event_type: str,
    summary: str,
    *,
    severity: str = "INFO",
    source: str = "jarvis",
    category: str = "security",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    event = {
        "timestamp": _utc_now(),
        "category": str(category or "security"),
        "source": str(source or "jarvis"),
        "event_type": str(event_type or "event"),
        "severity": _normalize_severity(severity),
        "summary": str(summary or "")[:2000],
        "metadata": {str(k): _json_safe(v) for k, v in (metadata or {}).items()},
    }
    try:
        EVENT_DIR.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            with open(EVENT_LOG, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass

    if event["category"] == "security" and event["severity"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        try:
            from integration.memory import memory

            memory.log_threat(event["event_type"], event["summary"], event["severity"])
        except Exception:
            pass
    elif event["category"] == "automation":
        try:
            from integration.memory import memory

            status = "error" if event["severity"] in {"HIGH", "CRITICAL"} else "success"
            memory.log_automation(event["event_type"], event["summary"], status)
        except Exception:
            pass
    return event


def read_security_events(limit: int = 100, category: str = "", min_severity: str = "INFO") -> list[dict[str, Any]]:
    if not EVENT_LOG.exists():
        return []
    threshold = SEVERITY_ORDER.get(_normalize_severity(min_severity), 0)
    events: list[dict[str, Any]] = []
    try:
        lines = EVENT_LOG.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return []
    for line in reversed(lines):
        if len(events) >= limit:
            break
        try:
            event = json.loads(line)
        except Exception:
            continue
        if category and event.get("category") != category:
            continue
        if SEVERITY_ORDER.get(_normalize_severity(event.get("severity", "INFO")), 0) < threshold:
            continue
        events.append(event)
    return list(reversed(events))


def summarize_security_events(limit: int = 50) -> str:
    events = read_security_events(limit=limit)
    if not events:
        return "No normalized Jarvis events recorded yet."
    severity_counts = Counter(event.get("severity", "INFO") for event in events)
    source_counts = Counter(event.get("source", "unknown") for event in events)
    recent_high = [
        event for event in events
        if event.get("severity") in {"HIGH", "CRITICAL"}
    ][-5:]
    lines = [f"Normalized Jarvis events: {len(events)} recent entries."]
    lines.append("Severity: " + ", ".join(f"{key}={value}" for key, value in sorted(severity_counts.items())))
    lines.append("Sources: " + ", ".join(f"{key}={value}" for key, value in source_counts.most_common(5)))
    if recent_high:
        lines.append("Recent high-risk events:")
        for event in recent_high:
            lines.append(f"- [{event['severity']}] {event['source']}:{event['event_type']} - {event['summary'][:180]}")
    return "\n".join(lines)
