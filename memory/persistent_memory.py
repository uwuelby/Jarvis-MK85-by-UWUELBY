"""
Jarvis Persistent Memory System
- Survives restarts via SQLite + JSON
- Categorized: facts, conversations, tasks
- Reliable and fast
"""

import json
import os
import shutil
import sqlite3
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict

BASE_DIR     = Path(__file__).resolve().parent.parent
MEMORY_DIR   = BASE_DIR / "memory" / "data"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH      = MEMORY_DIR / "jarvis_memory.db"
FACTS_PATH   = MEMORY_DIR / "facts.json"
FACTS_BACKUP = MEMORY_DIR / "facts.json.bak"
BACKUP_DIR   = MEMORY_DIR / "backup"

_lock = threading.Lock()

class PersistentMemory:
    def __init__(self):
        self._init_db()
        self._load_facts()
        print(f"[MEMORY] ✅ Persistent memory loaded. DB: {DB_PATH}")

    def _init_db(self):
        """Create SQLite database with tables and durable journaling."""
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=FULL;")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    user_msg  TEXT,
                    jarvis_msg TEXT,
                    session   TEXT
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    task      TEXT,
                    status    TEXT DEFAULT 'pending',
                    priority  TEXT DEFAULT 'normal',
                    due_date  TEXT,
                    completed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    event_type TEXT,
                    content   TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_conv_ts ON conversations(timestamp);
                CREATE INDEX IF NOT EXISTS idx_task_status ON tasks(status);
            """)

    def _load_facts(self):
        """Load important facts from JSON with backup recovery."""
        self.facts = {}
        if FACTS_PATH.exists():
            try:
                self.facts = json.loads(FACTS_PATH.read_text(encoding='utf-8'))
                return
            except Exception:
                print("[PersistentMemory] ⚠️ Facts file corrupted, attempting restore from backup.")
        if FACTS_BACKUP.exists():
            try:
                self.facts = json.loads(FACTS_BACKUP.read_text(encoding='utf-8'))
                shutil.copy2(FACTS_BACKUP, FACTS_PATH)
                print("[PersistentMemory] ✅ Facts restored from backup.")
                return
            except Exception:
                pass
        self.facts = {}

    def _save_facts(self):
        with _lock:
            if FACTS_PATH.exists():
                try:
                    shutil.copy2(FACTS_PATH, FACTS_BACKUP)
                    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
                    timestamp_file = BACKUP_DIR / f"facts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    shutil.copy2(FACTS_PATH, timestamp_file)
                except Exception:
                    pass
            FACTS_PATH.write_text(
                json.dumps(self.facts, ensure_ascii=False, indent=2),
                encoding='utf-8'
            )

    # ── Save conversations ────────────────────────────────────────────────────
    def save_conversation(self, user_msg: str, jarvis_msg: str, session: str = ""):
        """Save conversation to database"""
        with _lock:
            with sqlite3.connect(str(DB_PATH)) as conn:
                conn.execute(
                    "INSERT INTO conversations (timestamp, user_msg, jarvis_msg, session) VALUES (?,?,?,?)",
                    (datetime.now().isoformat(), user_msg[:1000], jarvis_msg[:1000], session)
                )

    def get_recent_conversations(self, n: int = 20) -> List[Dict]:
        """Get last N conversations"""
        with sqlite3.connect(str(DB_PATH)) as conn:
            rows = conn.execute(
                "SELECT timestamp, user_msg, jarvis_msg FROM conversations ORDER BY id DESC LIMIT ?",
                (n,)
            ).fetchall()
        return [{"time": r[0][:16], "user": r[1], "jarvis": r[2]} for r in reversed(rows)]

    def search_conversations(self, query: str, n: int = 10) -> List[Dict]:
        """Search conversations"""
        with sqlite3.connect(str(DB_PATH)) as conn:
            rows = conn.execute(
                "SELECT timestamp, user_msg, jarvis_msg FROM conversations "
                "WHERE user_msg LIKE ? OR jarvis_msg LIKE ? ORDER BY id DESC LIMIT ?",
                (f"%{query}%", f"%{query}%", n)
            ).fetchall()
        return [{"time": r[0][:16], "user": r[1], "jarvis": r[2]} for r in rows]

    # ── Tasks ─────────────────────────────────────────────────────────────────
    def add_task(self, task: str, priority: str = "normal",
                 due_date: str = "") -> int:
        """Add new task"""
        with _lock:
            with sqlite3.connect(str(DB_PATH)) as conn:
                cur = conn.execute(
                    "INSERT INTO tasks (timestamp, task, status, priority, due_date) VALUES (?,?,?,?,?)",
                    (datetime.now().isoformat(), task, "pending", priority, due_date)
                )
                return cur.lastrowid

    def complete_task(self, task_id: int):
        """Mark task as done"""
        with _lock:
            with sqlite3.connect(str(DB_PATH)) as conn:
                conn.execute(
                    "UPDATE tasks SET status='done', completed_at=? WHERE id=?",
                    (datetime.now().isoformat(), task_id)
                )

    def get_pending_tasks(self) -> List[Dict]:
        """Get incomplete tasks"""
        with sqlite3.connect(str(DB_PATH)) as conn:
            rows = conn.execute(
                "SELECT id, task, priority, due_date, timestamp FROM tasks "
                "WHERE status='pending' ORDER BY priority DESC, timestamp ASC"
            ).fetchall()
        return [{"id": r[0], "task": r[1], "priority": r[2],
                 "due": r[3], "added": r[4][:16]} for r in rows]

    # ── Facts ─────────────────────────────────────────────────────────────────
    def save_fact(self, category: str, key: str, value: str):
        """Save important fact"""
        if category not in self.facts:
            self.facts[category] = {}
        self.facts[category][key] = {
            "value":   value,
            "saved_at": datetime.now().isoformat()
        }
        self._save_facts()
        print(f"[MEMORY] 💾 Fact saved: {category}/{key} = {value}")

    def get_fact(self, category: str, key: str) -> Optional[str]:
        """Get fact value"""
        return self.facts.get(category, {}).get(key, {}).get("value")

    def get_all_facts(self) -> Dict:
        """Get all facts"""
        return self.facts

    def delete_fact(self, category: str, key: str):
        """Delete a fact"""
        if category in self.facts and key in self.facts[category]:
            del self.facts[category][key]
            self._save_facts()

    # ── Format for prompt ──────────────────────────────────────────────────────
    def format_for_prompt(self) -> str:
        """Format memory for system prompt"""
        sections = []

        # 1. Important facts
        if self.facts:
            lines = ["[KNOWN FACTS ABOUT THE USER]"]
            for category, items in self.facts.items():
                for key, data in items.items():
                    val = data.get("value", "")
                    lines.append(f"  • {category}/{key}: {val}")
            sections.append("\n".join(lines))

        # 2. Pending tasks
        pending = self.get_pending_tasks()
        if pending:
            lines = [f"[PENDING TASKS — {len(pending)} items]"]
            for t in pending[:5]:
                lines.append(f"  • [{t['id']}] {t['task']} (priority: {t['priority']})")
            sections.append("\n".join(lines))

        # 3. Recent conversations
        recent = self.get_recent_conversations(8)
        if recent:
            lines = ["[RECENT CONVERSATION HISTORY]"]
            for c in recent[-5:]:
                lines.append(f"  [{c['time']}] User: {c['user'][:80]}")
                lines.append(f"           Jarvis: {c['jarvis'][:80]}")
            sections.append("\n".join(lines))

        return "\n\n".join(sections)

    def get_stats(self) -> str:
        """Get memory statistics"""
        with sqlite3.connect(str(DB_PATH)) as conn:
            conv_count  = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
            task_count  = conn.execute("SELECT COUNT(*) FROM tasks WHERE status='pending'").fetchone()[0]
            done_count  = conn.execute("SELECT COUNT(*) FROM tasks WHERE status='done'").fetchone()[0]
        fact_count = sum(len(v) for v in self.facts.values())
        return (
            f"Memory stats: {conv_count} conversations, "
            f"{fact_count} facts, {task_count} pending tasks, "
            f"{done_count} completed tasks."
        )

# Global instance
_memory = None

def get_memory() -> PersistentMemory:
    global _memory
    if _memory is None:
        _memory = PersistentMemory()
    return _memory
