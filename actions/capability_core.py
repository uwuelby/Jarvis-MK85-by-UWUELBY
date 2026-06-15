import importlib.util
import os
import shutil
import subprocess
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]


CAPABILITY_GROUPS = {
    "compute": [
        ("Local Python", "python"),
        ("PowerShell", "powershell"),
        ("WSL", "wsl"),
        ("Compute Core", "compute_core"),
        ("Process Optimizer", "process_optimizer"),
        ("Autonomous code helper", "code_helper"),
        ("Dev agent", "dev_agent"),
        ("Engineering design core", "engineering_design"),
    ],
    "intelligence": [
        ("News tracker", "news_tracker"),
        ("Predictive analytics", "predictive_analytics"),
        ("Project inspector", "project_inspector"),
        ("Automation reports", "automation_manager"),
        ("Normalized event stream", "security_events"),
        ("Context core", "context_core"),
    ],
    "personal": [
        ("Daily planner", "daily_planner"),
        ("Reminders", "reminder"),
        ("Productivity tracker", "productivity_tracker"),
        ("Weather (Open-Meteo)", "weather_report"),
    ],
    "security": [
        ("Kali bridge", "kali"),
        ("Network monitor", "network_monitor"),
        ("Network guardian", "network_guardian"),
        ("Security monitor", "security_monitor"),
        ("Cyber threat analysis", "cyber_threat_analysis"),
    ],
    "learning": [
        ("Adaptive learning", "adaptive_learning"),
        ("Learning companion", "learning_companion"),
        ("Persistent memory", "memory"),
    ],
    "devices": [
        ("MQTT gadget control", "gadget_control"),
        ("Environment automation", "environment_automation"),
        ("Vision monitor", "vision"),
        ("Computer control", "computer_control"),
    ],
    "future": [
        ("Distributed consciousness", "distributed_consciousness"),
        ("Neural interface", "neural_interface"),
        ("Quantum assistant", "quantum_assistant"),
    ],
}


MODULE_FILES = {
    "network_monitor": BASE_DIR / "actions" / "network_monitor.py",
    "network_guardian": BASE_DIR / "actions" / "network_guardian.py",
    "weather_report": BASE_DIR / "actions" / "weather_report.py",
    "security_monitor": BASE_DIR / "actions" / "security_monitor.py",
    "cyber_threat_analysis": BASE_DIR / "actions" / "cyber_threat_analysis.py",
    "adaptive_learning": BASE_DIR / "actions" / "adaptive_learning.py",
    "predictive_analytics": BASE_DIR / "actions" / "predictive_analytics.py",
    "learning_companion": BASE_DIR / "actions" / "learning_companion.py",
    "memory": BASE_DIR / "memory",
    "gadget_control": BASE_DIR / "actions" / "gadget_control.py",
    "environment_automation": BASE_DIR / "actions" / "environment_automation.py",
    "vision": BASE_DIR / "vision" / "jarvis_vision.py",
    "computer_control": BASE_DIR / "actions" / "computer_control.py",
    "compute_core": BASE_DIR / "actions" / "compute_core.py",
    "process_optimizer": BASE_DIR / "actions" / "process_optimizer.py",
    "code_helper": BASE_DIR / "actions" / "code_helper.py",
    "dev_agent": BASE_DIR / "actions" / "dev_agent.py",
    "engineering_design": BASE_DIR / "actions" / "engineering_design.py",
    "daily_planner": BASE_DIR / "actions" / "scheduler_assistant.py",
    "context_core": BASE_DIR / "actions" / "context_core.py",
    "reminder": BASE_DIR / "actions" / "reminder.py",
    "productivity_tracker": BASE_DIR / "actions" / "productivity_tracker.py",
    "news_tracker": BASE_DIR / "actions" / "news_tracker.py",
    "project_inspector": BASE_DIR / "actions" / "project_inspector.py",
    "automation_manager": BASE_DIR / "actions" / "automation_manager.py",
    "security_events": BASE_DIR / "actions" / "security_events.py",
    "distributed_consciousness": BASE_DIR / "actions" / "distributed_consciousness.py",
    "neural_interface": BASE_DIR / "actions" / "neural_interface.py",
    "quantum_assistant": BASE_DIR / "actions" / "quantum_assistant.py",
}


PYTHON_PACKAGES = {
    "psutil": "system metrics",
    "paramiko": "SSH automation",
    "PIL": "image/HUD rendering",
    "numpy": "audio/data processing",
    "sounddevice": "microphone streaming",
}


def _ok(label: str, detail: str = "") -> str:
    return f"OK  {label}{': ' + detail if detail else ''}"


def _warn(label: str, detail: str = "") -> str:
    return f"WARN {label}{': ' + detail if detail else ''}"


def _check_python_package(package: str, purpose: str) -> str:
    if importlib.util.find_spec(package) is not None:
        return _ok(package, purpose)
    return _warn(package, f"missing; needed for {purpose}")


def _check_command(command: str) -> str:
    path = shutil.which(command)
    return _ok(command, path) if path else _warn(command, "not found in PATH")


def _check_wsl() -> str:
    if os.name != "nt":
        return _warn("WSL", "host is not Windows")
    if not shutil.which("wsl"):
        return _warn("WSL", "wsl.exe not found")
    try:
        result = subprocess.run(
            ["wsl", "-l", "-q"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
        )
        stdout = (result.stdout or "").replace("\x00", "")
        stderr = (result.stderr or "").replace("\x00", "")
        distros = [line.strip() for line in stdout.splitlines() if line.strip()]
        if result.returncode == 0 and distros:
            return _ok("WSL", ", ".join(distros))
        return _warn("WSL", (stderr or "no distros found").strip())
    except Exception as exc:
        return _warn("WSL", str(exc))


def _check_kali_bridge() -> str:
    host = os.environ.get("KALI_SSH_HOST", "172.20.10.3")
    user = os.environ.get("KALI_SSH_USER", "kali")
    port = os.environ.get("KALI_SSH_PORT", "22")
    distro = os.environ.get("KALI_WSL_DISTRO", "kali-linux")
    return _ok("Kali bridge", f"SSH={user}@{host}:{port}, WSL distro={distro}")


def _check_module(key: str) -> str:
    if key == "kali":
        return _check_kali_bridge()
    path = MODULE_FILES.get(key)
    if path and path.exists():
        return _ok(key, str(path.relative_to(BASE_DIR)))
    return _warn(key, "module file not found")


def _format_capability_status(label: str, key: str) -> str:
    status = _check_module(key)
    if status.startswith("OK  "):
        detail = status[4:].split(": ", 1)[1] if ": " in status[4:] else ""
        return _ok(label, detail)
    if status.startswith("WARN "):
        detail = status[5:].split(": ", 1)[1] if ": " in status[5:] else ""
        return _warn(label, detail)
    return status


def _capability_report(scope: str = "all") -> str:
    scope = (scope or "all").lower().strip()
    groups = CAPABILITY_GROUPS if scope == "all" else {scope: CAPABILITY_GROUPS.get(scope, [])}
    if not any(groups.values()):
        return "Unknown capability scope. Use all, compute, security, learning, devices, or future."

    lines = ["Jarvis Capability Core"]
    lines.append("Mode: safe authorized control. Direct access requires configured protocols, keys, or local adapters.")

    if scope in ("all", "compute"):
        lines.append("")
        lines.append("[Runtime]")
        lines.extend(_check_python_package(pkg, purpose) for pkg, purpose in PYTHON_PACKAGES.items())
        lines.extend([_check_command("python"), _check_command("powershell"), _check_wsl()])

    for group_name, capabilities in groups.items():
        lines.append("")
        lines.append(f"[{group_name.upper()}]")
        for label, key in capabilities:
            if group_name == "compute" and key in {"python", "powershell", "wsl"}:
                continue
            lines.append(_format_capability_status(label, key))

    lines.append("")
    lines.append("[Recommended next steps]")
    lines.append("1. Configure Kali through WSL or KALI_SSH_* environment variables.")
    lines.append("2. Register only owned devices through MQTT/API adapters.")
    lines.append("3. Use adaptive_learning observe/train to grow local knowledge safely.")
    lines.append("4. Run predictive_analytics scope=all for system, global, threat, and project risk warnings.")
    return "\n".join(lines)


def capability_core_action(parameters: dict | None = None, **kwargs) -> str:
    if not isinstance(parameters, dict):
        parameters = {}
    if kwargs:
        parameters = {**kwargs, **parameters}
    action = str(parameters.get("action", "status")).lower().strip()
    scope = str(parameters.get("scope", "all")).lower().strip()

    if action in {"status", "audit", "health", "report"}:
        return _capability_report(scope)

    if action == "recommend":
        return (
            "Recommended upgrade path: connect Kali via WSL/SSH, register MQTT devices, "
            "start network_monitor, run adaptive_learning on your projects, then use "
            "predictive_analytics scope=all for global trend, threat, and codebase early warnings. "
            "I will keep access limited to systems you own or explicitly authorize."
        )

    return "Unknown capability core action. Use status, audit, health, report, or recommend."
