import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

import psutil
from memory.memory_layers import get_short_term, query_midterm
from actions.security_events import read_security_events

MODULE_DIR = Path(__file__).resolve().parent
BASE_DIR = MODULE_DIR.parent
PREDICTION_LOG = MODULE_DIR / "predictive_analytics_log.jsonl"
NEWS_TOPICS_PATH = MODULE_DIR / "news_topics.json"
DEFAULT_PROJECTS_DIR = Path.home() / "Desktop" / "JarvisProjects"

PROJECT_RISK_PATTERNS = {
    "hardcoded_secret": re.compile(r"(password\s*=|api[_-]?key\s*=|secret\s*=|token\s*=)", re.IGNORECASE),
    "unsafe_shell": re.compile(r"\b(subprocess\.run|subprocess\.Popen|os\.system|os\.popen)\b"),
    "exec_eval": re.compile(r"\b(exec|eval)\s*\("),
    "insecure_http": re.compile(r"http://", re.IGNORECASE),
    "unsafe_yaml": re.compile(r"yaml\.load\(", re.IGNORECASE),
    "broad_exception": re.compile(r"except\s+Exception\s*:"),
}

CODE_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".sh", ".ps1", ".yml", ".yaml", ".json", ".env"}
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".next", ".cache"}


def _write_prediction_log(entry: dict) -> None:
    try:
        with open(PREDICTION_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _load_tracked_topics() -> list[str]:
    try:
        if NEWS_TOPICS_PATH.exists():
            data = json.loads(NEWS_TOPICS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [str(item).strip() for item in data if str(item).strip()]
    except Exception:
        pass
    return []


def _add(predictions: list[dict], severity: str, area: str, message: str, recommendation: str) -> None:
    predictions.append({
        "severity": severity,
        "area": area,
        "message": message,
        "recommendation": recommendation,
    })


def _resolve_project_path(project_name: str = "", project_path: str = "") -> Path | None:
    if project_path:
        candidate = Path(project_path).expanduser()
        return candidate if candidate.exists() and candidate.is_dir() else None
    if project_name:
        candidate = DEFAULT_PROJECTS_DIR / project_name
        return candidate if candidate.exists() and candidate.is_dir() else None
    if DEFAULT_PROJECTS_DIR.exists():
        return DEFAULT_PROJECTS_DIR
    return BASE_DIR


def _scan_project(project_dir: Path, max_files: int = 450) -> tuple[dict, list[dict]]:
    stats = {
        "path": str(project_dir),
        "files_scanned": 0,
        "lines": 0,
        "languages": Counter(),
        "todos": 0,
        "risk_patterns": Counter(),
        "large_files": 0,
        "test_files": 0,
    }
    predictions: list[dict] = []

    for path in project_dir.rglob("*"):
        if stats["files_scanned"] >= max_files:
            break
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in CODE_SUFFIXES:
            continue
        try:
            size = path.stat().st_size
            if size > 512_000:
                stats["large_files"] += 1
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        stats["files_scanned"] += 1
        stats["lines"] += text.count("\n") + 1
        suffix = path.suffix.lower().lstrip(".") or "unknown"
        stats["languages"][suffix] += 1
        lower_name = path.name.lower()
        if "test" in lower_name or "spec" in lower_name:
            stats["test_files"] += 1
        stats["todos"] += len(re.findall(r"\b(TODO|FIXME|HACK|BUG)\b", text, re.IGNORECASE))

        snippet = text[:8000]
        for risk_name, pattern in PROJECT_RISK_PATTERNS.items():
            if pattern.search(snippet):
                stats["risk_patterns"][risk_name] += 1

    if stats["todos"] >= 10:
        _add(
            predictions,
            "medium",
            "project",
            f"{stats['todos']} TODO/FIXME/HACK/BUG markers were found.",
            "Convert the most risky markers into tracked tasks before the next release.",
        )
    if stats["risk_patterns"].get("hardcoded_secret", 0):
        _add(
            predictions,
            "high",
            "project-security",
            f"{stats['risk_patterns']['hardcoded_secret']} possible hardcoded secret pattern(s) found.",
            "Move credentials to environment variables or a secrets manager and rotate exposed values.",
        )
    if stats["risk_patterns"].get("unsafe_shell", 0) >= 3:
        _add(
            predictions,
            "medium",
            "project-security",
            "Multiple shell/subprocess call sites detected.",
            "Review command construction, quote user input, and prefer structured APIs where possible.",
        )
    if stats["risk_patterns"].get("exec_eval", 0):
        _add(
            predictions,
            "high",
            "project-security",
            "Dynamic exec/eval usage detected.",
            "Remove dynamic execution or strictly constrain trusted inputs.",
        )
    if stats["risk_patterns"].get("insecure_http", 0):
        _add(
            predictions,
            "medium",
            "project-security",
            "Plain HTTP references detected.",
            "Prefer HTTPS for external endpoints unless this is an intentional local/lab target.",
        )
    if stats["files_scanned"] >= 25 and stats["test_files"] == 0:
        _add(
            predictions,
            "medium",
            "project-quality",
            "No obvious test/spec files were found in the scanned codebase.",
            "Add focused regression tests around the highest-risk workflows.",
        )
    if stats["large_files"]:
        _add(
            predictions,
            "low",
            "project-maintenance",
            f"{stats['large_files']} large code/config file(s) were skipped.",
            "Split very large files or scan them separately if they are important.",
        )
    if stats["files_scanned"] >= max_files:
        _add(
            predictions,
            "low",
            "project-scale",
            f"Project scan hit the {max_files} file limit.",
            "Run a narrower scan on the most active project folder for deeper predictions.",
        )

    return stats, predictions


def _global_trend_predictions(topic: str = "", live_search: bool = False) -> list[dict]:
    predictions: list[dict] = []
    topics = [topic] if topic else _load_tracked_topics()
    if not topics:
        topics = ["cybersecurity threats", "AI security", "software supply chain", "global technology risks"]

    topic_text = " ".join(topics).lower()
    if any(term in topic_text for term in ["cyber", "security", "malware", "ransomware", "supply chain"]):
        _add(
            predictions,
            "high",
            "global-threats",
            "Tracked topics indicate elevated cyber and supply-chain risk.",
            "Keep dependencies patched, monitor authentication logs, and verify backups.",
        )
    if any(term in topic_text for term in ["ai", "automation", "agent", "llm"]):
        _add(
            predictions,
            "medium",
            "global-ai",
            "AI/automation trends can increase both productivity and social-engineering risk.",
            "Treat unexpected links, generated scripts, and credential prompts as high-risk until verified.",
        )
    if any(term in topic_text for term in ["market", "finance", "energy", "conflict", "geopolitical"]):
        _add(
            predictions,
            "medium",
            "global-stability",
            "Tracked global themes may affect infrastructure, pricing, or service availability.",
            "Prepare fallback providers and avoid single points of failure.",
        )

    if live_search:
        try:
            from actions.web_search import web_search
            query = (
                "Emerging global technology and cybersecurity threats this week. "
                f"Focus topics: {', '.join(topics[:6])}. Provide likely near-term risks and mitigations."
            )
            result = web_search({"query": query, "mode": "search"})
            _add(
                predictions,
                "info",
                "global-live",
                "Live trend scan completed.",
                result[:900],
            )
        except Exception as exc:
            _add(
                predictions,
                "low",
                "global-live",
                f"Live trend scan unavailable: {exc}",
                "Use news_tracker track/forecast once web search credentials or network access are available.",
            )

    return predictions


def _format_predictions(predictions: list[dict], project_stats: dict | None = None) -> str:
    if not predictions:
        return "Predictive analytics found no imminent issues. System, network, global, and project signals appear stable."

    severity_order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    predictions = sorted(predictions, key=lambda item: severity_order.get(item["severity"], 9))
    lines = ["Predictive analytics report:"]
    if project_stats:
        langs = ", ".join(f"{k}:{v}" for k, v in project_stats["languages"].most_common(5)) or "unknown"
        lines.append(
            f"Project scan: {project_stats['files_scanned']} files, {project_stats['lines']} lines, languages: {langs}."
        )
    for item in predictions:
        lines.append(
            f"[{item['severity'].upper()}] {item['area']}: {item['message']} "
            f"Recommendation: {item['recommendation']}"
        )
    return "\n".join(lines)


def predictive_analytics_action(parameters: dict) -> str:
    params = parameters or {}
    action = str(params.get("action", "forecast")).lower().strip()
    scope = str(params.get("scope", "system")).lower().strip()
    topic = str(params.get("topic", "")).strip()
    project_name = str(params.get("project_name", "")).strip()
    project_path = str(params.get("project_path", "")).strip()
    live_search = bool(params.get("live_search", False))
    predictions: list[dict] = []
    project_stats = None

    if action in {"status", "watch"}:
        return (
            "Predictive analytics module is active. Supported scopes: system, network, developer, "
            "project, global, threats, all. Use live_search=true for online global trend scans."
        )

    try:
        cpu = psutil.cpu_percent(interval=0.3)
        mem = psutil.virtual_memory().percent
        if cpu >= 80:
            _add(predictions, "medium", "system", "CPU utilization is high.", "Pause noncritical jobs or move heavy tasks to another worker.")
        if mem >= 82:
            _add(predictions, "medium", "system", "Memory pressure is rising.", "Close unused apps and avoid launching large scans until memory recovers.")
    except Exception:
        _add(predictions, "low", "system", "Unable to sample CPU/memory metrics on this host.", "Check psutil installation and permissions.")

    try:
        root = "C:\\" if os.name == "nt" else "/"
        disk = psutil.disk_usage(root).percent
        if disk >= 78:
            _add(predictions, "medium", "system", "Disk usage is above 78%.", "Clean temporary files and rotate logs before automation jobs fill the disk.")
    except Exception:
        pass

    if scope in ("system", "all"):
        try:
            battery = psutil.sensors_battery()
            if battery is not None:
                if battery.percent < 25 and not battery.power_plugged:
                    _add(predictions, "high", "system", "Battery is low and unplugged.", "Connect power before long-running scans or code generation.")
        except Exception:
            pass

    if scope in ("network", "threats", "all"):
        try:
            connections = [c for c in psutil.net_connections() if c.status == "ESTABLISHED"]
            if len(connections) >= 50:
                _add(predictions, "medium", "network", "Many active network connections detected.", "Run network_monitor connections/threats and check unknown remote endpoints.")
        except Exception:
            pass

        recent_events = read_security_events(limit=80, min_severity="MEDIUM")
        high_events = [event for event in recent_events if event.get("severity") in {"HIGH", "CRITICAL"}]
        automation_errors = [
            event for event in recent_events
            if event.get("category") == "automation" and event.get("severity") in {"MEDIUM", "HIGH", "CRITICAL"}
        ]
        if high_events:
            sources = sorted({str(event.get("source", "unknown")) for event in high_events})
            _add(
                predictions,
                "high",
                "event-stream",
                f"{len(high_events)} high-risk normalized event(s) were recorded recently.",
                f"Review sources: {', '.join(sources[:6])}. Run automation_manager report for details.",
            )
        if len(automation_errors) >= 3:
            _add(
                predictions,
                "medium",
                "automation",
                f"{len(automation_errors)} recent automation/Kali errors were recorded.",
                "Pause new autonomous actions until the failing commands are reviewed and sudo/network prerequisites are stable.",
            )

    if scope in ("developer", "project", "all"):
        habits = query_midterm("habit", limit=20) + query_midterm("project", limit=20)
        if habits:
            habit_text = " ".join(str(h.get("value", "")) for h in habits).lower()
            if any(x in habit_text for x in ["deadline", "release", "launch", "ship"]):
                _add(predictions, "medium", "developer", "A deadline or release window appears imminent.", "Freeze risky changes, verify tests, and prepare rollback steps.")
            if any(x in habit_text for x in ["security", "audit", "hardening", "pentest", "vulnerability"]):
                _add(predictions, "medium", "developer", "Your project habits show security focus.", "Schedule a vulnerability scan and dependency review.")
            if any(x in habit_text for x in ["refactor", "cleanup", "rewrite"]):
                _add(predictions, "medium", "developer", "Refactor work is likely coming.", "Keep regression coverage strong and update documentation.")
            if any(x in habit_text for x in ["performance", "optimize", "slow", "lag"]):
                _add(predictions, "medium", "developer", "Performance concerns are rising.", "Use profiling to guide optimization and avoid regressions.")
        else:
            _add(predictions, "low", "developer", "No developer habit data is available yet.", "Use adaptive_learning observe_codebase or record_habit to improve predictions.")

    if scope in ("project", "developer", "all") or project_name or project_path:
        project_dir = _resolve_project_path(project_name, project_path)
        if project_dir:
            project_stats, project_predictions = _scan_project(project_dir)
            predictions.extend(project_predictions)
        else:
            _add(predictions, "low", "project", "No project path was found for codebase analysis.", "Pass project_path or create ~/Desktop/JarvisProjects.")

    if scope in ("global", "threats", "all") or topic or live_search:
        predictions.extend(_global_trend_predictions(topic=topic, live_search=live_search))

    recent = get_short_term()
    if recent:
        text = " ".join(item.get("text", "") for item in recent[-40:]).lower()
        if "error" in text or "failed" in text or "не удалось" in text:
            _add(predictions, "medium", "conversation", "Recent errors suggest an emerging stability risk.", "Investigate failing services before adding new automation.")
        if "slow" in text or "lag" in text or "задержка" in text:
            _add(predictions, "medium", "conversation", "Recent messages mention slowness.", "Check CPU/RAM/disk and profile active tasks.")

    report = _format_predictions(predictions, project_stats=project_stats)
    _write_prediction_log({
        "timestamp": datetime.now().isoformat(),
        "action": action,
        "scope": scope,
        "topic": topic,
        "project_name": project_name,
        "project_path": project_path,
        "prediction_count": len(predictions),
        "high_count": sum(1 for item in predictions if item.get("severity") == "high"),
        "report": report[:2000],
    })
    return report
