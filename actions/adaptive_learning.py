from pathlib import Path
import json
import re
import time
from collections import Counter
from learning.online_learning import record_signal, lightweight_update
from memory.memory_layers import get_short_term, query_midterm, remember

MODULE_DIR = Path(__file__).resolve().parent
ADAPTIVE_LOG = MODULE_DIR / "adaptive_log.jsonl"


def _log_entry(entry: dict) -> None:
    try:
        with open(ADAPTIVE_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def adaptive_learning_action(parameters: dict) -> str:
    action = parameters.get("action", "status").lower()
    text = str(parameters.get("text", "")).strip()
    language = str(parameters.get("language", "")).strip()

    if action == "observe":
        if not text:
            return "Provide text, code, or documentation for observation."
        record_signal("observation", {"length": len(text)}, text[:200])
        remember("adaptive", f"obs_{int(time.time())}", text, emotion="neutral", source="adaptive")
        _log_entry({"type": "observe", "timestamp": int(time.time()), "text": text[:1000]})
        return "Observation recorded. I am learning from the material you provided."

    if action == "observe_codebase":
        project_path = str(parameters.get("project_path", "")).strip()
        project_name = str(parameters.get("project_name", "")).strip()
        if project_path:
            root = Path(project_path).expanduser()
        elif project_name:
            root = Path.home() / "Desktop" / "JarvisProjects" / project_name
        else:
            return "Specify project_path or project_name to observe a codebase."

        if not root.exists() or not root.is_dir():
            return f"Project path not found: {root}."

        file_types = Counter()
        todo_count = 0
        snippet_count = 0
        for path in root.rglob("*"):
            if path.is_file():
                ext = path.suffix.lower().lstrip('.') or "unknown"
                file_types[ext] += 1
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                todo_count += len([_ for _ in re.findall(r"\b(TODO|FIXME|HACK|BUG)\b", text, re.IGNORECASE)])
                snippet_count += 1

        top_types = ", ".join(f"{k}:{v}" for k, v in file_types.most_common(5)) or "none"
        summary = (
            f"Observed project '{root.name}'. Files: {sum(file_types.values())}. "
            f"Common file types: {top_types}. TODO markers: {todo_count}."
        )
        remember("project", f"codebase_{root.name}", summary, emotion="neutral", source="adaptive", importance="high")
        _log_entry({"type": "observe_codebase", "timestamp": int(time.time()), "project": root.name, "summary": summary})
        return summary

    if action == "record_habit":
        habit = str(parameters.get("habit", "")).strip()
        if not habit:
            return "Describe the habit you want me to remember."
        remember("habit", f"habit_{int(time.time())}", habit, emotion="neutral", source="adaptive", importance="high")
        _log_entry({"type": "habit", "timestamp": int(time.time()), "habit": habit})
        return f"Habit recorded: {habit}"

    if action == "suggest":
        habits = query_midterm("habit", limit=12)
        projects = query_midterm("project", limit=12)
        if not habits and not projects:
            return "No habits or project observations recorded yet. Use record_habit or observe_codebase first."

        text_pool = " ".join([h.get("value", "") for h in habits + projects]).lower()
        recommendations = []
        if any(x in text_pool for x in ["security", "audit", "hardening", "pentest", "vulnerability"]):
            recommendations.append("Prioritize a security review and dependency audit before the next release.")
        if any(x in text_pool for x in ["deadline", "release", "launch", "ship"]):
            recommendations.append("A release is likely soon. Freeze high-risk changes and verify regression tests.")
        if any(x in text_pool for x in ["refactor", "cleanup", "rewrite"]):
            recommendations.append("Refactor planning is active. Keep strong tests and incremental backups.")
        if any(x in text_pool for x in ["performance", "optimize", "slow", "lag"]):
            recommendations.append("Profile critical paths and avoid speculative optimization.")
        if not recommendations:
            recommendations.append("Maintain your current flow and capture the next key project milestone.")

        return "Suggested actions based on habits and projects: " + " ".join(recommendations)

    if action == "learn_language":
        if not language:
            return "Specify a language name to learn."
        remember("adaptive", f"language_{language}_{int(time.time())}", f"Learning {language}", emotion="neutral", source="adaptive")
        _log_entry({"type": "language", "timestamp": int(time.time()), "language": language})
        return f"Adaptive learning engaged for {language}. I will absorb examples and documentation as they arrive."

    if action == "train":
        result = lightweight_update("observation")
        return f"Adaptive learner update complete: {result.get('status', 'ok')}."

    if action == "status":
        count = 0
        try:
            if ADAPTIVE_LOG.exists():
                count = sum(1 for _ in ADAPTIVE_LOG.open("r", encoding="utf-8"))
        except Exception:
            count = 0
        return f"Adaptive learning module is active. Observations recorded: {count}."

    return "Unknown adaptive learning action. Use observe, learn_language, train, or status."
