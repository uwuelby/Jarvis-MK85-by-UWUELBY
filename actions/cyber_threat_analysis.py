from pathlib import Path
import json
from datetime import datetime
from typing import List
from actions.security_monitor import security_monitor_action
from actions.network_monitor import network_monitor_action, _get_active_connections, block_threat_ip
from actions.security_events import log_security_event

MODULE_DIR = Path(__file__).resolve().parent
LOG_PATH = MODULE_DIR / "cyber_threat_analysis_log.jsonl"
MODULE_DIR.mkdir(parents=True, exist_ok=True)


def _write_log(entry: dict) -> None:
    entry = {**entry, "timestamp": datetime.now().isoformat()}
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass
    log_security_event(
        str(entry.get("type", "cyber_analysis")),
        str(entry.get("result") or entry.get("ip") or "Cyber threat analysis event"),
        severity="INFO",
        source="cyber_threat_analysis",
        category="security",
        metadata={k: v for k, v in entry.items() if k not in {"result"}},
    )


def _format_connections(conns: List[dict]) -> str:
    if not conns:
        return "No active connections found."
    lines = []
    for c in conns[:15]:
        suspicious = " ⚠️" if c.get("suspicious") else ""
        lines.append(f"{c['local']} -> {c['remote']} | {c['process']}{suspicious}")
    return "\n".join(lines)


def _detect_threats() -> str:
    scan = security_monitor_action({"action": "advanced_scan"})
    ports = network_monitor_action({"action": "check_ports"})
    return f"Threat summary:\n{scan}\n\nPort check:\n{ports}"


def _perform_auto_defense() -> str:
    conns = _get_active_connections()
    blocked = []
    errors = []
    suspicious_ports = {21, 23, 69, 135, 139, 445, 3389, 5900, 8080, 8443, 8888, 1337, 31337, 4444, 5555, 6666, 7777, 9999}
    for conn in conns:
        try:
            remote_ip = conn.get("remote_ip")
            port = int(conn.get("remote_port", 0) or 0)
            if conn.get("suspicious") or port in suspicious_ports:
                if remote_ip and remote_ip not in blocked:
                    result = block_threat_ip(remote_ip)
                    blocked.append(remote_ip)
                    errors.append(result)
        except Exception as e:
            errors.append(f"Error processing {conn}: {e}")
    if not blocked:
        return "No suspicious connections required auto-defense at this time."
    return "Auto-defense results:\n" + "\n".join(errors)


def _profile_vulnerabilities() -> str:
    return security_monitor_action({"action": "vuln_profile"})


def _build_report() -> str:
    status = security_monitor_action({"action": "status"})
    scan = _detect_threats()
    return f"Cyber threat report:\n{status}\n\n{scan}"


def cyber_threat_analysis_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).strip().lower()
    ip = str(parameters.get("ip", "")).strip()

    if action == "status":
        return security_monitor_action({"action": "status"})

    if action == "scan":
        result = _detect_threats()
        _write_log({"type": "scan", "result": result[:500]})
        return result

    if action == "auto_defend":
        result = _perform_auto_defense()
        _write_log({"type": "auto_defend", "result": result[:500]})
        return result

    if action == "profile":
        result = _profile_vulnerabilities()
        _write_log({"type": "profile", "result": result[:500]})
        return result

    if action == "block_ip":
        if not ip:
            return "Provide an IP address to block."
        result = block_threat_ip(ip)
        _write_log({"type": "block_ip", "ip": ip, "result": result})
        return result

    if action == "report":
        return _build_report()

    return (
        "Unknown cyber_threat_analysis action. Use status, scan, auto_defend, profile, block_ip, or report."
    )
