import re
import shlex
import shutil
import socket
import subprocess
from typing import Any, Optional
from urllib.parse import urlparse

TARGET_PATTERN = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b"
)
URL_PATTERN = re.compile(r"https?://[\w\-\.]+(?:[:\d]+)?(?:/\S*)?")

PROFESSIONAL_TOOLS = [
    "whois", "dig", "nslookup", "curl", "theHarvester", "amass", "subfinder",
    "assetfinder", "whatweb", "wappalyzer", "nmap", "gobuster"
]


def _extract_target(command: str) -> Optional[str]:
    url_match = URL_PATTERN.search(command)
    if url_match:
        parsed = urlparse(url_match.group(0))
        return parsed.netloc or parsed.path
    match = TARGET_PATTERN.search(command)
    if match:
        return match.group(0)
    return None


def _tool_exists(tool: str) -> bool:
    return shutil.which(tool) is not None


def _run_command(args: list[str], timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        output = (result.stdout or result.stderr or "").strip()
        if not output:
            return "Инструмент запустился, но ничего не вернул."
        return output
    except FileNotFoundError:
        return f"Инструмент не найден: {args[0]}"
    except subprocess.TimeoutExpired:
        return "Выполнение команды превысило лимит времени."
    except Exception as e:
        return f"Ошибка исполнения: {e}"


def _summarize_whois(raw: str) -> str:
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    fields: dict[str, list[str] | str] = {}
    for line in lines:
        if ":" not in line:
            continue
        key, value = [part.strip() for part in line.split(":", 1)]
        if key in ["Name Server"]:
            fields.setdefault(key, []).append(value)
        elif key in ["Domain Name", "Registrar", "Creation Date", "Registry Expiry Date", "Registrar Registration Expiration Date", "Updated Date", "Registrant Country", "Registrant Organization", "Registrant Email"]:
            fields[key] = value
    if not fields:
        return raw

    summary = [f"WHOIS summary for {fields.get('Domain Name', 'target')}"]
    if registrar := fields.get("Registrar"):
        summary.append(f"Registrar: {registrar}")
    if created := fields.get("Creation Date"):
        summary.append(f"Created: {created}")
    if expiry := fields.get("Registry Expiry Date") or fields.get("Registrar Registration Expiration Date"):
        summary.append(f"Expires: {expiry}")
    if updated := fields.get("Updated Date"):
        summary.append(f"Updated: {updated}")
    if country := fields.get("Registrant Country"):
        summary.append(f"Registrant Country: {country}")
    if org := fields.get("Registrant Organization"):
        summary.append(f"Registrant Org: {org}")
    if email := fields.get("Registrant Email"):
        summary.append(f"Registrant Email: {email}")
    if nameservers := fields.get("Name Server"):
        summary.append(f"Name Servers: {', '.join(nameservers[:5])}")
    return "\n".join(summary)


def _run_remote_command(kali: Optional[Any], args: list[str], timeout: int = 30) -> Optional[str]:
    if kali is None:
        return None
    remote_cmd = shlex.join(args)
    try:
        code, output = kali.run_command(remote_cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return f"Удалённая команда '{args[0]}' превысила лимит времени ({timeout} сек)."
    except Exception as exc:
        return f"Удалённая команда '{args[0]}' завершилась ошибкой: {exc}"
    if code == -1:
        return None
    if output:
        return output
    return "Удалённая команда выполнена, но вывода нет."


def _local_or_remote(tool: str, args: list[str], kali: Optional[Any] = None, timeout: int = 30) -> str:
    if _tool_exists(tool):
        return _run_command(args, timeout=timeout)
    remote = _run_remote_command(kali, args, timeout=timeout)
    if remote is not None:
        return f"{tool} не установлен локально. Выполняю через Kali:\n" + remote
    return f"{tool} не установлен. Установите {tool} или подключитесь к Kali."


def _run_whois(target: str, kali: Optional[Any] = None) -> str:
    raw = _local_or_remote("whois", ["whois", target], kali=kali, timeout=45)
    prefix = ""
    if raw.startswith("whois не установлен локально. Выполняю через Kali:\n"):
        prefix, raw = raw.split("\n", 1)
        prefix += "\n"
    if "Domain Name:" in raw:
        summary = _summarize_whois(raw)
        return prefix + summary
    return raw


def _run_dns_recon(target: str, kali: Optional[Any] = None) -> str:
    sections = []
    if _tool_exists("dig"):
        for record in ["A", "AAAA", "MX", "NS", "TXT", "CNAME"]:
            sections.append(f"== {record} records ==")
            sections.append(_run_command(["dig", "+short", target, record], timeout=20))
    elif _tool_exists("nslookup"):
        sections.append("== nslookup summary ==")
        sections.append(_run_command(["nslookup", target], timeout=20))
    else:
        remote = _run_remote_command(kali, ["dig", "+short", target, "A"], timeout=20)
        if remote is not None:
            sections.append("dig/nslookup не доступны локально. Выполняю через Kali:")
            sections.append(remote)
            return "\n".join(sections)
        sections.append("dig/nslookup не доступны на этой системе.")
    return "\n".join(sections)


def _run_http_info(target: str, kali: Optional[Any] = None) -> str:
    if _tool_exists("curl"):
        return _run_command(["curl", "-I", "-L", "-s", target], timeout=20)
    remote = _run_remote_command(kali, ["curl", "-I", "-L", "-s", target], timeout=20)
    if remote is not None:
        return "curl не установлен локально. Выполняю через Kali:\n" + remote
    return "curl не установлен, HTTP-заголовки получить нельзя."


def _run_tech_stack(target: str, kali: Optional[Any] = None) -> str:
    if _tool_exists("whatweb"):
        return _run_command(["whatweb", target], timeout=25)
    remote = _run_remote_command(kali, ["whatweb", target], timeout=60)
    if remote is not None:
        return "whatweb не установлен локально. Выполняю через Kali:\n" + remote
    return "whatweb не установлен, технологический профиль получить нельзя."


def _run_passive_osint(target: str, kali: Optional[Any] = None) -> str:
    output = []
    if _tool_exists("theHarvester"):
        output.append("== passive OSINT: theHarvester ==")
        output.append(_run_command(["theHarvester", "-d", target, "-b", "all", "-l", "200"], timeout=120))
    else:
        remote = _run_remote_command(kali, ["theHarvester", "-d", target, "-b", "all", "-l", "200"], timeout=120)
        if remote is not None:
            output.append("theHarvester не установлен локально. Выполняю через Kali:")
            output.append(remote)

    if _tool_exists("amass"):
        output.append("== passive OSINT: amass enum ==")
        output.append(_run_command(["amass", "enum", "-d", target, "-passive", "-norecursive"], timeout=120))
    else:
        remote = _run_remote_command(kali, ["amass", "enum", "-d", target, "-passive", "-norecursive"], timeout=120)
        if remote is not None:
            output.append("amass не установлен локально. Выполняю через Kali:")
            output.append(remote)

    if _tool_exists("subfinder"):
        output.append("== passive OSINT: subfinder ==")
        output.append(_run_command(["subfinder", "-d", target, "-silent"], timeout=120))
    else:
        remote = _run_remote_command(kali, ["subfinder", "-d", target, "-silent"], timeout=120)
        if remote is not None:
            output.append("subfinder не установлен локально. Выполняю через Kali:\n" + remote)

    if _tool_exists("assetfinder"):
        output.append("== passive OSINT: assetfinder ==")
        output.append(_run_command(["assetfinder", "--subs-only", target], timeout=90))
    else:
        remote = _run_remote_command(kali, ["assetfinder", "--subs-only", target], timeout=90)
        if remote is not None:
            output.append("assetfinder не установлен локально. Выполняю через Kali:\n" + remote)

    if not output:
        return "Пассивная OSINT-выгрузка недоступна. Установите theHarvester/amass/subfinder/assetfinder или используйте Kali."
    return "\n".join(output)


def _run_enumeration(target: str, kali: Optional[Any] = None) -> str:
    if _tool_exists("gobuster"):
        return _run_command(["gobuster", "dir", "-u", f"http://{target}", "-w", "/usr/share/wordlists/dirb/common.txt", "-q"], timeout=120)
    remote = _run_remote_command(kali, ["gobuster", "dir", "-u", f"http://{target}", "-w", "/usr/share/wordlists/dirb/common.txt", "-q"], timeout=120)
    if remote is not None:
        return "gobuster не установлен локально. Выполняю через Kali:\n" + remote
    return "gobuster не установлен, веб-сканирование каталогов недоступно."


def _run_reverse_dns(target: str) -> str:
    try:
        if re.match(r"^\d{1,3}(?:\.\d{1,3}){3}$", target):
            return socket.gethostbyaddr(target)[0]
        return ", ".join(socket.gethostbyname_ex(target)[2])
    except Exception as e:
        return f"Reverse DNS lookup failed: {e}"


def _collect_full_profile(target: str, kali: Optional[Any] = None) -> str:
    output = [f"Профессиональный OSINT-профиль для: {target}", ""]
    output.append("1) WHOIS")
    output.append(_run_whois(target, kali=kali))
    output.append("")
    output.append("2) DNS и сетевые записи")
    output.append(_run_dns_recon(target, kali=kali))
    output.append("")
    output.append("3) HTTP/WEB-информация")
    output.append(_run_http_info(target, kali=kali))
    output.append("")
    output.append("4) Технологический профиль")
    output.append(_run_tech_stack(target, kali=kali))
    output.append("")
    output.append("5) Passive OSINT")
    output.append(_run_passive_osint(target, kali=kali))
    output.append("")
    output.append("6) Об enumeration")
    output.append(_run_enumeration(target, kali=kali))
    output.append("")
    output.append("7) Reverse DNS")
    output.append(_run_reverse_dns(target))
    return "\n".join(output)


def collect_info(command: str, kali: Optional[Any] = None) -> str:
    lower_command = command.lower()
    target = _extract_target(command)
    if not target:
        return (
            "Профессиональный OSINT: укажите цель — IP-адрес, доменное имя или URL. "
            "Например: 'osint whois example.com' или 'osint recon http://example.com'."
        )

    if "whois" in lower_command:
        return _run_whois(target, kali=kali)

    if any(word in lower_command for word in ["dns", "nslookup", "dig"]):
        return _run_dns_recon(target, kali=kali)

    if any(word in lower_command for word in ["http", "curl", "headers", "web"]):
        return _run_http_info(target, kali=kali)

    if any(word in lower_command for word in ["tech", "whatweb", "wappalyzer", "stack"]):
        return _run_tech_stack(target, kali=kali)

    if any(word in lower_command for word in ["passive", "harvester", "amass", "subfinder", "assetfinder"]):
        return _run_passive_osint(target, kali=kali)

    if any(word in lower_command for word in ["enum", "gobuster", "directory", "dirb"]):
        return _run_enumeration(target, kali=kali)

    if "recon" in lower_command or "osint" in lower_command or "развед" in lower_command:
        return _collect_full_profile(target, kali=kali)

    return (
        "Профессиональный OSINT готов. "
        "Используйте: 'osint whois target.com', 'osint dns target.com', 'osint recon target.com', "
        "или 'osint passive target.com'."
    )
