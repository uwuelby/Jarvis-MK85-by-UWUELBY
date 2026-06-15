from pathlib import Path
import json
from datetime import datetime
from memory.memory_layers import remember, query_midterm

MODULE_DIR = Path(__file__).resolve().parent
PRODUCTIVITY_LOG = MODULE_DIR / "productivity_log.jsonl"
PRODUCTIVITY_LOG.parent.mkdir(parents=True, exist_ok=True)


def _write_log(entry: dict) -> None:
    try:
        with open(PRODUCTIVITY_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _suggest_improvements(notes: list[str]) -> str:
    text = " ".join(notes).lower()
    suggestions = []
    if "blocked" in text or "stuck" in text:
        suggestions.append("Break the problem into smaller tasks and unblock the next immediate step.")
    if "late" in text or "delay" in text or "overdue" in text:
        suggestions.append("Review priorities and focus on the highest-impact task first.")
    if "meeting" in text or "interrupt" in text:
        suggestions.append("Protect a focused time block and silence notifications for deep work.")
    if "review" in text or "test" in text or "security" in text:
        suggestions.append("Add a short review checkpoint before closing the task.")
    if not suggestions:
        suggestions.append("Keep progress cycles short and capture the next milestone clearly.")
    return " ".join(suggestions)


def productivity_tracker_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    project = str(parameters.get("project", "")).strip()
    progress = str(parameters.get("progress", "")).strip()
    milestone = str(parameters.get("milestone", "")).strip()
    notes = str(parameters.get("notes", "")).strip()

    if action == "log":
        if not progress:
            return "Provide a progress update to log."
        record = {
            "project": project or "general",
            "progress": progress,
            "milestone": milestone,
            "notes": notes,
            "timestamp": datetime.now().isoformat(),
        }
        remember("productivity", f"progress_{int(datetime.now().timestamp())}", json.dumps(record, ensure_ascii=False), emotion="neutral", source="productivity", importance="high")
        _write_log({"type": "log", "record": record, "timestamp": datetime.now().isoformat()})
        return f"Progress logged for {record['project'] or 'general'}: {progress[:120]}"

    if action == "milestone":
        if not milestone:
            return "Specify a milestone name to record."
        remember("productivity", f"milestone_{int(datetime.now().timestamp())}", milestone, emotion="neutral", source="productivity", importance="high")
        _write_log({"type": "milestone", "milestone": milestone, "timestamp": datetime.now().isoformat()})
        return f"Milestone recorded: {milestone}"

    if action == "suggest":
        notes_list = [item.get("value", "") for item in query_midterm("productivity", limit=15)]
        if notes:
            notes_list.append(notes)
        suggestion = _suggest_improvements(notes_list)
        _write_log({"type": "suggest", "notes": notes_list, "suggestion": suggestion, "timestamp": datetime.now().isoformat()})
        return suggestion

    if action == "status":
        recent = query_midterm("productivity", limit=5)
        if not recent:
            return "Productivity tracker is active. No progress records yet."
        return "Recent productivity notes: " + ", ".join(item.get("value", "") for item in recent)

    return "Unknown productivity action. Use log, milestone, suggest, or status."
