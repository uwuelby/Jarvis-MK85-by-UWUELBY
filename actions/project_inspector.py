from pathlib import Path
import json
import re
from collections import Counter
from datetime import datetime

MODULE_DIR = Path(__file__).resolve().parent
PROJECT_INSPECTOR_LOG = MODULE_DIR / "project_inspector_log.jsonl"
DEFAULT_PROJECTS_DIR = Path.home() / "Desktop" / "JarvisProjects"

SECURITY_PATTERNS = {
    "exec_eval": re.compile(r"\b(exec|eval)\b"),
    "shell_subprocess": re.compile(r"\b(subprocess\.run|subprocess\.Popen|os\.system|os\.popen)\b"),
    "hardcoded_credentials": re.compile(r"(password\s*=|api[_-]?key\s*=|secret\s*=)", re.IGNORECASE),
    "insecure_http": re.compile(r"http://", re.IGNORECASE),
    "unsafe_yaml": re.compile(r"yaml\.load\(", re.IGNORECASE),
}


def _write_log(entry: dict) -> None:
    try:
        with open(PROJECT_INSPECTOR_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _safe_project_dir(project_name: str | None, project_path: str | None) -> Path | None:
    if project_path:
        candidate = Path(project_path).expanduser()
        return candidate if candidate.exists() else None
    if project_name:
        candidate = DEFAULT_PROJECTS_DIR / project_name
        return candidate if candidate.exists() else None
    if DEFAULT_PROJECTS_DIR.exists():
        return DEFAULT_PROJECTS_DIR
    return None


def _gather_project_stats(project_dir: Path) -> dict:
    stats = {
        "total_files": 0,
        "total_lines": 0,
        "languages": Counter(),
        "todos": 0,
        "security_warnings": Counter(),
        "top_files": Counter(),
    }

    for path in project_dir.rglob("*"):
        if path.is_file():
            stats["total_files"] += 1
            text = path.read_text(encoding="utf-8", errors="ignore")
            stats["total_lines"] += text.count("\n") + 1
            suffix = path.suffix.lower().lstrip('.') or "unknown"
            stats["languages"][suffix] += 1
            stats["todos"] += len(re.findall(r"\b(TODO|FIXME|HACK|BUG)\b", text, re.IGNORECASE))

            if suffix in ("py", "js", "ts", "sh", "ps1"): 
                snippet = text[:5000]
                for warning_name, pattern in SECURITY_PATTERNS.items():
                    if pattern.search(snippet):
                        stats["security_warnings"][warning_name] += 1
            if path.stat().st_size > 0:
                stats["top_files"][path.name] += 1

    stats["top_files"] = dict(stats["top_files"].most_common(6))
    return stats


def _format_stats(project_dir: Path, stats: dict, scan_security: bool = False) -> str:
    languages = ", ".join(f"{lang}:{count}" for lang, count in stats["languages"].most_common())
    warnings = []
    if stats["todos"]:
        warnings.append(f"{stats['todos']} TODO/FIXME markers found.")
    if scan_security and stats["security_warnings"]:
        for name, count in stats["security_warnings"].items():
            warnings.append(f"{count} occurrences of {name.replace('_', ' ')}")

    summary = [
        f"Project: {project_dir.name}",
        f"Location: {project_dir}",
        f"Files: {stats['total_files']}",
        f"Lines: {stats['total_lines']}",
        f"Languages: {languages or 'unknown'}",
        f"Top files by name count: {', '.join(f'{name} ({count})' for name, count in stats['top_files'].items())}",
    ]
    if warnings:
        summary.append("Warnings: " + "; ".join(warnings))
    else:
        summary.append("No immediate project warnings detected.")
    return " \n".join(summary)


def _list_projects() -> str:
    if not DEFAULT_PROJECTS_DIR.exists():
        return "No personal project folder found on Desktop. Create a folder at ~/Desktop/JarvisProjects first."
    projects = [p.name for p in DEFAULT_PROJECTS_DIR.iterdir() if p.is_dir()]
    if not projects:
        return "No personal projects found in ~/Desktop/JarvisProjects."
    return "Tracked personal projects: " + ", ".join(sorted(projects))


def project_inspector_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    project_name = str(parameters.get("project_name", "")).strip()
    project_path = str(parameters.get("project_path", "")).strip()

    if action == "status":
        return _list_projects()

    if action == "list_projects":
        return _list_projects()

    project_dir = _safe_project_dir(project_name or None, project_path or None)
    if not project_dir:
        return "Provide an existing project_name or project_path, sir."

    stats = _gather_project_stats(project_dir)
    result = _format_stats(project_dir, stats, scan_security=(action == "scan_security"))
    _write_log({
        "action": action,
        "project": project_dir.name,
        "path": str(project_dir),
        "timestamp": datetime.now().isoformat(),
        "summary": result[:1000],
    })
    return result


if __name__ == "__main__":
    print(project_inspector_action({"action": "status"}))
