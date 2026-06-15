from pathlib import Path
import json
import socket
import subprocess
from datetime import datetime
from typing import Callable, Optional

MODULE_DIR = Path(__file__).resolve().parent
MODULE_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = MODULE_DIR / "security_monitor_log.jsonl"


def _write_log(entry: dict) -> None:
    entry = {**entry, "timestamp": datetime.now().isoformat()}
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _safe_import_psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _get_local_network_prefix() -> str:
    try:
        local_ip = _get_local_ip()
        parts = local_ip.split(".")
        return ".".join(parts[:3]) + "."
    except Exception:
        return "192.168.1."


def _get_listening_services():
    psutil = _safe_import_psutil()
    if not psutil:
        return []

    services = []
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "LISTEN":
                local = conn.laddr
                services.append({
                    "pid": conn.pid,
                    "port": local.port,
                    "address": local.ip,
                    "proto": conn.type,
                    "process": _get_process_name(psutil, conn.pid),
                })
    except Exception:
        pass
    return services


def _get_process_name(psutil, pid: int) -> str:
    try:
        proc = psutil.Process(pid)
        return proc.name()
    except Exception:
        return "unknown"


def _get_active_connections():
    psutil = _safe_import_psutil()
    if not psutil:
        return []

    connections = []
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.status != "ESTABLISHED" or not conn.raddr:
                continue
            remote_ip = conn.raddr.ip
            remote_port = conn.raddr.port
            local_ip = conn.laddr.ip
            local_port = conn.laddr.port
            connections.append({
                "pid": conn.pid,
                "process": _get_process_name(psutil, conn.pid),
                "local": f"{local_ip}:{local_port}",
                "remote": f"{remote_ip}:{remote_port}",
                "remote_port": remote_port,
                "remote_ip": remote_ip,
            })
    except Exception:
        pass
    return connections


def _is_suspicious_port(port: int) -> bool:
    suspicious_ports = {
        21, 23, 69, 135, 139, 445, 3389, 5900, 8080, 8443, 8888,
        1337, 31337, 6667, 4444, 5555, 6666, 7777, 9999,
    }
    return port in suspicious_ports


def _detect_advanced_attack_vectors() -> str:
    connections = _get_active_connections()
    if not connections:
        return "No established network connections detected for advanced analysis."

    suspicious = []
    remote_counts = {}
    for conn in connections:
        remote_counts[conn["remote"]] = remote_counts.get(conn["remote"], 0) + 1
        if _is_suspicious_port(conn["remote_port"]):
            suspicious.append(
                f"Suspicious remote port {conn['remote_port']} used by {conn['process']} ({conn['remote']})"
            )

    repeaters = [remote for remote, count in remote_counts.items() if count >= 4]
    if repeaters:
        suspicious.append(
            f"Repeated outbound connections to the same remote endpoints: {', '.join(repeaters[:5])}"
        )

    if len(connections) > 30:
        suspicious.append(f"High number of active outbound connections: {len(connections)}")

    if not suspicious:
        return "No advanced attack vectors detected in current network traffic."

    summary = ["Advanced attack vector indicators detected:"] + suspicious[:10]
    _write_log({"type": "advanced_scan", "findings": suspicious[:10]})
    return "\n".join(summary)


def _profile_vulnerabilities() -> str:
    services = _get_listening_services()
    if not services:
        return "Unable to profile local services; psutil is unavailable or no listening services were found."

    risky = []
    for svc in services:
        port = svc.get("port")
        proc = svc.get("process", "unknown").lower()
        if port in {21, 23, 69, 135, 139, 445, 3389, 5900, 9200, 9300, 6379, 11211}:
            risky.append(f"Service {proc} listening on risky port {port}")
        if proc in {"telnet.exe", "ftp.exe", "vncserver", "sshd", "nginx", "httpd", "apache2"}:
            risky.append(f"Potential vulnerable service: {proc} on port {port}")

    if not risky:
        profile = "No obvious vulnerable listening services found. System appears lower risk for common exposed services."
    else:
        profile = "Vulnerability profile:\n" + "\n".join(risky[:12])

    _write_log({"type": "vulnerability_profile", "services": services, "findings": risky[:12]})
    return profile


def _detect_behavioral_risk(user: str = "") -> str:
    psutil = _safe_import_psutil()
    if not psutil:
        return "Behavioral analysis unavailable: psutil library not installed."

    try:
        sessions = psutil.users()
        current_hour = datetime.now().hour
        risk_notes = []
        remote_sessions = [s for s in sessions if s.host]
        if remote_sessions:
            risk_notes.append(f"Remote or network logins detected: {len(remote_sessions)} session(s).")

        if current_hour < 6:
            risk_notes.append("Activity outside normal business hours detected.")

        suspicious_images = {"powershell.exe", "pwsh.exe", "cmd.exe", "net.exe", "regedit.exe", "taskmgr.exe", "rundll32.exe"}
        suspicious_processes = []
        for proc in psutil.process_iter(["pid", "name", "username", "cmdline"]):
            name = (proc.info.get("name") or "").lower()
            if name in suspicious_images:
                suspicious_processes.append(f"{name} (pid {proc.info.get('pid')})")
            if user and proc.info.get("username") and user.lower() in proc.info.get("username").lower():
                suspicious_processes.append(f"User {user} process: {name} (pid {proc.info.get('pid')})")

        if suspicious_processes:
            risk_notes.append(
                f"Suspicious interactive processes: {', '.join(suspicious_processes[:8])}"
            )

        if not risk_notes:
            return "Behavioral analysis did not identify suspicious patterns at this moment."

        _write_log({"type": "behavior_analysis", "user": user, "findings": risk_notes})
        return "Behavioral risk indicators:\n" + "\n".join(risk_notes[:8])
    except Exception as e:
        return f"Behavioral analysis error: {e}"


def _get_report(last_n: int = 20) -> str:
    if not LOG_FILE.exists():
        return "No security monitor reports logged yet."
    lines = LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
    recent = lines[-last_n:] if len(lines) > last_n else lines
    return "\n".join(recent)


def security_monitor_action(parameters: dict, **kwargs) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    user = str(parameters.get("user", "")).strip()
    last_n = int(parameters.get("last_n", 20) or 20)

    if action == "status":
        local_ip = _get_local_ip()
        prefix = _get_local_network_prefix()
        return (
            f"Security monitor ready. Local IP: {local_ip}. "
            f"Network prefix: {prefix}. "
            f"Log entries: {len(LOG_FILE.read_text(encoding='utf-8').splitlines()) if LOG_FILE.exists() else 0}."
        )
    if action == "advanced_scan":
        return _detect_advanced_attack_vectors()
    if action == "vuln_profile":
        return _profile_vulnerabilities()
    if action == "behavior_analysis":
        return _detect_behavioral_risk(user=user)
    if action == "report":
        return _get_report(last_n)

    return (
        "Unknown security_monitor action. Use status, advanced_scan, vuln_profile, "
        "behavior_analysis, or report."
    )
