import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Any

from .memory_schema import MemoryEntry
from .vector_memory import vmem

BASE_DIR = Path(__file__).resolve().parent
SHORT_TERM_MAX = 50
MIDTERM_DAYS = 30

_short_term: list[dict] = []
_lock = Lock()

MEMORY_DB = BASE_DIR / "data" / "memory_layers.db"
MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)


def _init_db() -> None:
    with sqlite3.connect(str(MEMORY_DB)) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS midterm (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT,
                key TEXT,
                value TEXT,
                emotion TEXT,
                source TEXT,
                importance TEXT,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_midterm_updated ON midterm(updated_at);
        """)


_init_db()


def add_short_term(entry: dict) -> None:
    with _lock:
        _short_term.append(entry)
        if len(_short_term) > SHORT_TERM_MAX:
            _short_term.pop(0)


def get_short_term() -> list[dict]:
    with _lock:
        return list(_short_term)


def add_midterm(entry: MemoryEntry) -> None:
    with _lock:
        with sqlite3.connect(str(MEMORY_DB)) as conn:
            conn.execute(
                "INSERT INTO midterm (category, key, value, emotion, source, importance, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    entry.category,
                    entry.key,
                    entry.value,
                    entry.emotion,
                    entry.source,
                    entry.importance,
                    entry.created_at,
                    entry.updated_at,
                )
            )


def query_midterm(query: str, limit: int = 10) -> list[dict]:
    threshold = (datetime.now() - timedelta(days=MIDTERM_DAYS)).isoformat()
    with sqlite3.connect(str(MEMORY_DB)) as conn:
        rows = conn.execute(
            "SELECT category, key, value, emotion, source, importance, created_at FROM midterm "
            "WHERE updated_at >= ? AND (value LIKE ? OR key LIKE ?) "
            "ORDER BY updated_at DESC LIMIT ?",
            (threshold, f"%{query}%", f"%{query}%", limit)
        ).fetchall()
    return [dict(category=r[0], key=r[1], value=r[2], emotion=r[3], source=r[4], importance=r[5], created_at=r[6]) for r in rows]


def add_longterm(entry: MemoryEntry) -> None:
    if vmem:
        vmem.add(entry.value, meta={
            "category": entry.category,
            "key": entry.key,
            "emotion": entry.emotion,
            "source": entry.source,
            "importance": entry.importance,
        })


def get_longterm(query: str, limit: int = 5) -> list[dict]:
    if not vmem:
        return []
    return vmem.query(query, k=limit)


def remember(category: str, key: str, value: str, emotion: str = "neutral", source: str = "user", importance: str = "normal") -> dict:
    entry = MemoryEntry(
        category=category,
        key=key,
        value=value,
        emotion=emotion,
        source=source,
        importance=importance,
    )
    add_short_term(entry.to_dict())
    add_midterm(entry)
    add_longterm(entry)
    return entry.to_dict()


def format_for_prompt(query: str | None = None) -> str:
    recent = get_short_term()
    lines = ["[SHORT TERM CONTEXT — recent conversation and events]"]
    for item in recent[-10:]:
        category = item.get("category", "misc")
        key = item.get("key", "unknown")
        value = item.get("value", "")
        lines.append(f"• [{category}] {key} = {value}")
    if query:
        longterm = get_longterm(query, limit=5)
        if longterm:
            lines.append("\n[LONG TERM LEARNINGS — related to current query]")
            for item in longterm:
                if item.get("meta"):
                    lines.append(f"• {item['meta'].get('key')}: {item['meta'].get('source')} — {item['meta'].get('emotion')}")
    return "\n".join(lines) + "\n"
