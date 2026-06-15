from pathlib import Path
import json
import re
from datetime import datetime
from memory.memory_layers import remember, query_midterm

MODULE_DIR = Path(__file__).resolve().parent
LEARNING_LOG = MODULE_DIR / "learning_log.jsonl"
LEARNING_LOG.parent.mkdir(parents=True, exist_ok=True)


def _write_log(entry: dict) -> None:
    try:
        with open(LEARNING_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _extract_summary(content: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", content.strip())
    if len(sentences) <= 3:
        return content.strip()
    return " ".join(sentences[:3])


def _recommend_resources(topic: str) -> str:
    topic_lower = topic.lower()
    if "cyber" in topic_lower or "security" in topic_lower:
        return (
            "Start with OWASP Top 10, MITRE ATT&CK, and the latest NIST guidance. "
            "Then read tool-specific docs (nmap, Burp Suite) and practice with labs."
        )
    if "python" in topic_lower or "programming" in topic_lower:
        return (
            "Use official Python docs, Real Python tutorials, and a small hands-on project. "
            "Summarize each concept after practice."
        )
    if "machine" in topic_lower or "ml" in topic_lower:
        return (
            "Read an introductory course on supervised learning, then compare algorithms with code examples. "
            "Collect cheat-sheet notes for key equations and workflows."
        )
    return (
        f"Gather at least three high-quality resources for '{topic}', including an overview, a practical guide, and a hands-on example. "
        "Create structured notes with definitions, examples, and questions."
    )


def learning_companion_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    topic = str(parameters.get("topic", "")).strip()
    source = str(parameters.get("source", "")).strip()
    content = str(parameters.get("content", "")).strip()

    if action == "recommend":
        if not topic:
            return "Specify a topic to recommend study resources for."
        recommendation = _recommend_resources(topic)
        remember("learning", f"topic_{topic}_{int(datetime.now().timestamp())}", recommendation, emotion="neutral", source="learning", importance="high")
        _write_log({"type": "recommend", "topic": topic, "recommendation": recommendation, "timestamp": datetime.now().isoformat()})
        return recommendation

    if action == "summarize":
        if not content:
            return "Provide text or notes to summarize."
        summary = _extract_summary(content)
        remember("learning", f"summary_{int(datetime.now().timestamp())}", summary, emotion="neutral", source="learning", importance="high")
        _write_log({"type": "summarize", "topic": topic or "general", "summary": summary, "timestamp": datetime.now().isoformat()})
        return f"Summary: {summary}"

    if action == "track":
        if not topic:
            return "Specify a learning topic to track."
        note = source or "tracked"
        remember("learning", f"track_{topic}_{int(datetime.now().timestamp())}", f"Tracking {topic}: {note}", emotion="neutral", source="learning", importance="high")
        _write_log({"type": "track", "topic": topic, "note": note, "timestamp": datetime.now().isoformat()})
        return f"Learning topic tracked: {topic}."

    if action == "status":
        items = query_midterm("learning", limit=5)
        if not items:
            return "Learning companion is ready. No recent topics tracked yet."
        return "Recent tracked learning topics: " + ", ".join(item.get("value", "") for item in items)

    return "Unknown learning companion action. Use recommend, summarize, track, or status."
