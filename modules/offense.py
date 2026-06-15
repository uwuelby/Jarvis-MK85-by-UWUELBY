import json
import re
import shlex
import subprocess
from urllib.parse import urlparse

SSH_USER = "kali"
SSH_HOST = "172.20.10.3"
DEFAULT_TIMEOUT = 180

SAFE_HOST_PATTERN = re.compile(
    r"^(?:"
    r"(?:10|172\.(?:1[6-9]|2\d|3[0-1])|192\.168)\.\d{1,3}\.\d{1,3}$|"
    r"(?:[a-zA-Z0-9-]+\.)*(?:local|lab|test|internal|lan|localhost)$"
    r")$"
)

DANGEROUS_TOKEN_PATTERN = re.compile(r"[;&|`$><\n\r]")


def _quote(value: str) -> str:
    return shlex.quote(value.strip())


def _sanitize_extra_args(extra_args: str) -> str:
    extra_args = extra_args.strip()
    if not extra_args:
        return ""
    if DANGEROUS_TOKEN_PATTERN.search(extra_args):
        raise ValueError("Unsafe characters detected in tool options.")
    return extra_args


def is_safe_target(target: str) -> bool:
    target = target.strip()
    if not target:
        return False
    if SAFE_HOST_PATTERN.match(target):
        return True
    return False


def is_safe_url(target: str) -> bool:
    try:
        if not target.startswith("http"):
            target = f"https://{target}"
        parsed = urlparse(target)
        hostname = parsed.hostname or ""
        return bool(hostname and SAFE_HOST_PATTERN.match(hostname))
    except Exception:
        return False


def _run_remote(command: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    ssh_command = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=no",
        f"{SSH_USER}@{SSH_HOST}",
        "bash",
        "-lc",
        command,
    ]
    result = subprocess.run(
        ssh_command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    output = (result.stdout or result.stderr or "").strip()
    if result.returncode != 0:
        raise RuntimeError(output or f"returncode={result.returncode}")
    return output


def parse_nmap_json(raw_output: str) -> dict:
    if not raw_output:
        raise ValueError("Empty nmap output")
    try:
        return json.loads(raw_output)
    except json.JSONDecodeError:
        begin = raw_output.find("{")
        if begin >= 0:
            try:
                return json.loads(raw_output[begin:])
            except json.JSONDecodeError as exc:
                raise ValueError("Nmap JSON parse failed") from exc
        raise ValueError("Nmap JSON parse failed")


def _extract_target_from_text(text: str) -> str | None:
    ip_match = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text)
    if ip_match:
        return ip_match.group(0)
    url_match = re.search(r"(?:https?://)?([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})(?:/\S*)?", text)
    if url_match:
        return url_match.group(1)
    return None


def summarize_nmap_json(parsed: dict) -> str:
    if not isinstance(parsed, dict):
        return "Nmap JSON data is invalid."
    scan = parsed.get("scan") or {}
    if not isinstance(scan, dict) or not scan:
        return "Nmap scan completed, but no hosts were found in JSON output."

    summary_lines = []
    for host, details in scan.items():
        state = details.get("status", {}).get("state", "unknown")
        summary_lines.append(f"Host {host}: {state}")
        ports = details.get("ports") or []
        if isinstance(ports, list) and ports:
            port_lines = []
            for port in ports:
                port_id = port.get("portid") or port.get("port") or "?"
                proto = port.get("protocol", "tcp")
                state_name = port.get("state", {}).get("state", port.get("state", "unknown"))
                service = port.get("service", {}).get("name", "")
                port_lines.append(f"{port_id}/{proto} {state_name} {service}".strip())
            summary_lines.append("  " + "; ".join(port_lines))
        else:
            summary_lines.append("  No ports were reported.")
    return "\n".join(summary_lines)


def run_nmap(target: str, extra_args: str = "") -> str:
    if not target:
        return "Nmap target is missing."
    if not (is_safe_target(target) or is_safe_url(target)):
        return "Nmap target is not allowed. Use a lab/internal host only."
    safe_args = _sanitize_extra_args(extra_args)
    quoted_target = _quote(target)
    cmd = f"nmap -oJ - {safe_args} {quoted_target}".strip()
    try:
        raw = _run_remote(cmd)
        parsed = parse_nmap_json(raw)
        summary = summarize_nmap_json(parsed)
        return f"Nmap scan completed.\n{summary}"
    except ValueError as exc:
        return f"Nmap completed but JSON parsing failed: {exc}. Raw output:\n{raw}"
    except Exception as exc:
        return f"Nmap failed: {exc}"


def run_sqlmap(target: str, extra_args: str = "") -> str:
    if not target:
        return "Sqlmap target is missing."
    if not (is_safe_url(target) or is_safe_target(target)):
        return "Sqlmap target is not allowed. Use a lab/internal domain only."
    safe_args = _sanitize_extra_args(extra_args)
    quoted_target = _quote(target)
    cmd = f"sqlmap -u {quoted_target} --batch {safe_args}".strip()
    try:
        output = _run_remote(cmd, timeout=DEFAULT_TIMEOUT * 2)
        if len(output) > 1200:
            output = output[:1200] + "\n...[output truncated]"
        return f"Sqlmap completed.\n{output}"
    except Exception as exc:
        return f"Sqlmap failed: {exc}"


OFFENSE_KEYWORDS = [
    "kali", "hydra", "john", "hashcat", "nmap", "sqlmap", "nikto", "gobuster",
    "whatweb", "wpscan", "recon-ng", "dirb", "burpsuite", "aircrack", "aircrack-ng",
    "geoiplookup", "wfuzz", "netcat", "ncat", "enum4linux", "wireshark",
    "theharvester", "amass", "subfinder", "assetfinder"
]


def _needs_password_cracker_details(command: str) -> bool:
    cleaned = command.strip().lower()
    if cleaned == "hydra":
        return True
    if "hydra" in cleaned and not re.search(r"(-[lLpP]|-C|-M|://)", cleaned):
        return True
    if "john" in cleaned and not re.search(r"(-w\s|--wordlist|--rules|--stdin|--format|--incremental)", cleaned):
        return True
    if "hashcat" in cleaned and not re.search(r"(-m\s*\d+|--hash-type|--stdout|-a\s*\d+|--wordlist|--w)", cleaned):
        return True
    return False


def execute(command: str) -> str:
    lower_command = command.lower()
    if "sqlmap" in lower_command:
        target = _extract_target_from_text(command)
        if target:
            return run_sqlmap(target)
        return "Sqlmap uchun URL yoki host nomi kerak."
    if "nmap" in lower_command:
        target = _extract_target_from_text(command)
        if target:
            return run_nmap(target)
        return "Nmap uchun IP manzili yoki domen kerak."
    if _needs_password_cracker_details(command):
        return (
            "Parol sinovlari uchun etarli parametrlar kerak. "
            "Masalan: 'kali john --wordlist=/usr/share/wordlists/rockyou.txt hash.txt' yoki "
            "'kali hashcat -m 0 -a 0 hash.txt /usr/share/wordlists/rockyou.txt'."
        )

    if any(tool in lower_command for tool in OFFENSE_KEYWORDS):
        cleaned = command.strip()
        try:
            return _run_remote(cleaned)
        except Exception as exc:
            return f"Offense command failed: {exc}"

    return "Offense module could not identify a tool command. Use 'kali nmap <target>' or 'kali sqlmap <target>'."
