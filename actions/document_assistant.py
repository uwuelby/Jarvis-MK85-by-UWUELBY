from pathlib import Path
import json
import re
from datetime import datetime
from actions.file_controller import read_file, find_files
from memory.memory_layers import remember

MODULE_DIR = Path(__file__).resolve().parent
DOC_LOG = MODULE_DIR / "document_assistant_log.jsonl"
DOC_CONFIG = MODULE_DIR / "document_assistant_config.json"
DOC_CONFIG.parent.mkdir(parents=True, exist_ok=True)


def _write_log(entry: dict) -> None:
    try:
        with open(DOC_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _load_config() -> dict:
    try:
        if DOC_CONFIG.exists():
            return json.loads(DOC_CONFIG.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_config(data: dict) -> None:
    try:
        DOC_CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _extract_summary(content: str) -> str:
    text = content.strip().replace("\r\n", "\n")
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) <= 4:
        return text[:2000]
    return " ".join(sentences[:4])


def _make_outline(content: str) -> str:
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    headings = [line for line in lines if re.match(r"^(#{1,6}\s+|\*\s+|\d+\.|[A-Z][^\n]{10,})", line)]
    if headings:
        return "Document outline:\n" + "\n".join(f"- {h}" for h in headings[:15])
    chunks = [line for line in lines if len(line.split()) > 5]
    return "Outline:\n" + "\n".join(f"- {chunk[:60].rstrip()}..." for chunk in chunks[:8])


def _search_text(content: str, query: str) -> str:
    query_lower = query.lower()
    matches = []
    for line in content.splitlines():
        if query_lower in line.lower():
            matches.append(line.strip())
            if len(matches) >= 6:
                break
    if not matches:
        return f"No exact matches for '{query}' were found in the document."
    return f"Found {len(matches)} matching lines:\n" + "\n".join(matches)


def document_assistant_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    path = str(parameters.get("path", "")).strip()
    name = str(parameters.get("name", "")).strip()
    query = str(parameters.get("query", "")).strip()
    content = str(parameters.get("content", "")).strip()
    topic = str(parameters.get("topic", "")).strip()

    if action == "status":
        cfg = _load_config()
        tracked = cfg.get("tracked_documents", [])
        if not tracked:
            return "Document assistant is ready. No documents currently tracked."
        return "Tracked documents: " + ", ".join(tracked)

    if action == "track":
        target = name or path
        if not target:
            return "Provide a filename or path to track."
        cfg = _load_config()
        tracked = cfg.get("tracked_documents", [])
        if target in tracked:
            return f"Document already tracked: {target}."
        tracked.append(target)
        cfg["tracked_documents"] = tracked
        _save_config(cfg)
        _write_log({"type": "track", "target": target, "timestamp": datetime.now().isoformat()})
        return f"Document tracked: {target}."

    if action == "summarize":
        if not content:
            if name or path:
                content = read_file(path or "home", name)
                if content.startswith("Could not"):
                    return content
            else:
                return "Provide document content or file name to summarize."
        summary = _extract_summary(content)
        remember("documents", f"summary_{int(datetime.now().timestamp())}", summary, emotion="neutral", source="document", importance="medium")
        _write_log({"type": "summarize", "query": topic or name or path, "summary": summary[:400], "timestamp": datetime.now().isoformat()})
        return f"Summary:\n{summary}"

    if action == "structure":
        if not content:
            if name or path:
                content = read_file(path or "home", name)
                if content.startswith("Could not"):
                    return content
            else:
                return "Provide document content or file name to structure."
        outline = _make_outline(content)
        _write_log({"type": "structure", "query": topic or name or path, "outline": outline[:400], "timestamp": datetime.now().isoformat()})
        return outline

    if action == "search":
        if not query:
            return "Provide a search query to find within documents."
        if name or path:
            content = read_file(path or "home", name)
            if content.startswith("Could not"):
                return content
            result = _search_text(content, query)
            _write_log({"type": "search", "query": query, "target": name or path, "timestamp": datetime.now().isoformat()})
            return result
        found = find_files(name=query, extension="", path=path or "documents", max_results=15)
        _write_log({"type": "search_files", "query": query, "path": path or "documents", "result": found[:400], "timestamp": datetime.now().isoformat()})
        return found

    return "Unknown document_assistant action. Use status, track, summarize, structure, or search."
