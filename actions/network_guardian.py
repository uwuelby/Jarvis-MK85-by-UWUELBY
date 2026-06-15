"""Network Guardian — честный модуль «усиления Wi-Fi и защиты сети».

ВАЖНО (без магии): софт не увеличивает физическую пропускную способность Wi-Fi.
Реально модуль умеет:
  * speed     — измерить настоящую скорость загрузки и задержку;
  * wifi      — показать параметры Wi-Fi-адаптера (сигнал, канал, скорость линка);
  * dns       — найти самый быстрый DNS-резолвер и порекомендовать его;
  * scan      — кто сейчас подключён к вашей локальной сети (IP + MAC);
  * intruders — устройства, которых нет в доверенном списке (возможные «нахлебники»);
  * guard     — найти и (опц.) заблокировать чужие устройства в фаерволе;
  * optimize  — честные рекомендации по ускорению Wi-Fi;
  * report    — всё сразу: Wi-Fi + скорость + устройства + советы.

Строится поверх actions/network_monitor.py (сканирование, блокировка) и
config/trusted_devices.json (белый список).
"""

from __future__ import annotations

import re
import socket
import subprocess
import sys
import time
from pathlib import Path
import json

import requests

# Доверять корневым сертификатам ОС (корп. прокси/антивирус перехватывают HTTPS).
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

from actions.network_monitor import (
    _get_local_network,
    _get_local_ip,
    _quick_scan_network,
    block_threat_ip,
)
from actions.security_events import log_security_event

BASE_DIR = Path(__file__).resolve().parent.parent
TRUSTED_DEVICES_FILE = BASE_DIR / "config" / "trusted_devices.json"

IS_WINDOWS = sys.platform == "win32"
HTTP_TIMEOUT = 20

# Кандидаты DNS: (ip, имя)
_DNS_CANDIDATES = [
    ("1.1.1.1", "Cloudflare"),
    ("8.8.8.8", "Google"),
    ("9.9.9.9", "Quad9"),
    ("208.67.222.222", "OpenDNS"),
    ("94.140.14.14", "AdGuard"),
]

# Cloudflare speed endpoint — отдаёт N байт.
_SPEED_URL = "https://speed.cloudflare.com/__down"


# ── Доверенные устройства ──────────────────────────────────────────────────────
def _load_trusted() -> dict:
    try:
        if TRUSTED_DEVICES_FILE.exists():
            data = json.loads(TRUSTED_DEVICES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {"trusted_ips": [], "trusted_macs": []}


def _save_trusted(data: dict) -> None:
    try:
        TRUSTED_DEVICES_FILE.parent.mkdir(parents=True, exist_ok=True)
        TRUSTED_DEVICES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# ── ARP: IP -> MAC ──────────────────────────────────────────────────────────────
def _arp_table() -> dict:
    """Возвращает {ip: mac} из системной ARP-таблицы."""
    table = {}
    try:
        if IS_WINDOWS:
            out = subprocess.run("arp -a", shell=True, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=8).stdout
        else:
            out = subprocess.run(["arp", "-a"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=8).stdout
        for line in out.splitlines():
            ip_match = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", line)
            mac_match = re.search(r"([0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5})", line)
            if ip_match and mac_match:
                mac = mac_match.group(1).lower().replace("-", ":")
                table[ip_match.group(1)] = mac
    except Exception:
        pass
    return table


# ── Скорость интернета ──────────────────────────────────────────────────────────
def _measure_latency() -> int:
    """Минимальная TCP-задержка до быстрых хостов, мс (-1 если нет связи)."""
    best = -1
    for host, port, _ in [("1.1.1.1", 443, ""), ("8.8.8.8", 53, "")]:
        try:
            start = time.time()
            s = socket.create_connection((host, port), timeout=3)
            s.close()
            ms = round((time.time() - start) * 1000)
            best = ms if best < 0 else min(best, ms)
        except Exception:
            pass
    return best


def _speed_test(num_bytes: int = 25_000_000) -> str:
    latency = _measure_latency()
    try:
        start = time.time()
        downloaded = 0
        with requests.get(f"{_SPEED_URL}?bytes={num_bytes}", stream=True, timeout=HTTP_TIMEOUT) as r:
            r.raise_for_status()
            for chunk in r.iter_content(chunk_size=65536):
                downloaded += len(chunk)
        elapsed = max(time.time() - start, 0.001)
    except requests.exceptions.RequestException as e:
        return f"Не удалось измерить скорость: ошибка сети ({e})."
    except Exception as e:
        return f"Не удалось измерить скорость: {e}."

    mbps = (downloaded * 8) / elapsed / 1_000_000
    mb = downloaded / 1_000_000
    lat_text = f"{latency} мс" if latency >= 0 else "нет ответа"
    verdict = (
        "отлично" if mbps >= 100 else
        "хорошо" if mbps >= 50 else
        "средне" if mbps >= 20 else
        "медленно"
    )
    log_security_event("speed_test", f"{mbps:.1f} Mbps, {lat_text}", severity="INFO",
                       source="network_guardian", category="network")
    return (
        f"Скорость загрузки: {mbps:.1f} Мбит/с ({verdict}). "
        f"Скачано {mb:.0f} МБ за {elapsed:.1f} с. Задержка (ping): {lat_text}."
    )


# ── Wi-Fi адаптер ──────────────────────────────────────────────────────────────
def _wifi_info() -> str:
    if not IS_WINDOWS:
        return ("Детальная информация о Wi-Fi доступна на Windows через netsh. "
                "На этой ОС используйте системные сетевые утилиты.")
    try:
        out = subprocess.run("netsh wlan show interfaces", shell=True, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=8).stdout
    except Exception as e:
        return f"Не удалось получить данные Wi-Fi: {e}."

    if not out or "There is no wireless interface" in out or "нет беспровод" in out.lower():
        return "Беспроводной адаптер не найден или Wi-Fi выключен (возможно, подключение по кабелю)."

    def grab(*keys) -> str | None:
        for line in out.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                kl = k.strip().lower()
                if any(key in kl for key in keys):
                    return v.strip()
        return None

    ssid = grab("ssid") or "?"
    signal = grab("signal", "сигнал") or "?"
    radio = grab("radio type", "тип радио") or "?"
    band = grab("band", "диапазон") or ""
    channel = grab("channel", "канал") or "?"
    rx = grab("receive rate", "скорость приема") or "?"
    tx = grab("transmit rate", "скорость передачи") or "?"

    advice = ""
    try:
        sig_pct = int(re.sub(r"[^0-9]", "", signal))
        if sig_pct < 50:
            advice = " Слабый сигнал — подойдите ближе к роутеру или используйте репитер/mesh."
        elif sig_pct < 70:
            advice = " Сигнал средний — стоит проверить расположение роутера."
    except Exception:
        pass

    band_note = ""
    if "2.4" in (band or "") or "2,4" in (band or ""):
        band_note = " Вы на 2.4 ГГц — если роутер поддерживает 5 ГГц, переключитесь для большей скорости."

    return (
        f"Wi-Fi: сеть «{ssid}», сигнал {signal}, {radio} {band}, канал {channel}. "
        f"Линк: приём {rx}, передача {tx}.{band_note}{advice}"
    )


# ── DNS бенчмарк ────────────────────────────────────────────────────────────────
def _dns_benchmark() -> str:
    results = []
    for ip, name in _DNS_CANDIDATES:
        samples = []
        for _ in range(3):
            try:
                start = time.time()
                s = socket.create_connection((ip, 53), timeout=2)
                s.close()
                samples.append((time.time() - start) * 1000)
            except Exception:
                pass
        if samples:
            results.append((round(sum(samples) / len(samples)), name, ip))
    if not results:
        return "Не удалось измерить DNS — нет связи с резолверами."
    results.sort()
    lines = [f"  {name} ({ip}): {ms} мс" for ms, name, ip in results]
    best_ms, best_name, best_ip = results[0]
    return (
        "Скорость DNS-резолверов (меньше — лучше):\n" + "\n".join(lines) +
        f"\nРекомендую {best_name} ({best_ip}) — самый быстрый ({best_ms} мс). "
        "Смена DNS ускоряет открытие сайтов, но не влияет на пропускную способность."
    )


# ── Сканирование / нарушители ────────────────────────────────────────────────────
def _scan_devices() -> list[dict]:
    """Реальный список устройств. Источник истины — ARP-таблица (там только хосты
    с подтверждённым MAC). Ping-перебор используется лишь чтобы «прогреть» ARP,
    т.к. на некоторых роутерах ping ложно отвечает за все адреса подсети."""
    prefix = _get_local_network()
    pinged = _quick_scan_network(prefix)  # прогрев ARP
    arp = _arp_table()
    local_ip = _get_local_ip()
    gateway = {f"{prefix}1", f"{prefix}254"}

    # Реальные хосты = есть в ARP с валидным MAC + сам хост.
    ips = set(arp.keys()) | {local_ip}
    devices = []
    for ip in ips:
        if not ip.startswith(prefix):
            continue
        mac = arp.get(ip, "?")
        devices.append({
            "ip": ip,
            "mac": mac,
            "hostname": pinged.get(ip, {}).get("hostname", "unknown"),
            "is_self": ip == local_ip,
            "is_gateway": ip in gateway,
            "mac_known": mac != "?",
        })
    devices.sort(key=lambda d: tuple(int(x) for x in d["ip"].split(".")))
    return devices


def _format_scan(devices: list[dict]) -> str:
    if not devices:
        return "В локальной сети устройства не обнаружены."
    lines = []
    for d in devices:
        tag = " (это вы)" if d["is_self"] else " (роутер)" if d["is_gateway"] else ""
        lines.append(f"  {d['ip']:<15} {d['mac']:<18} {d['hostname']}{tag}")
    return (f"Реально подключено {len(devices)} устройств (по MAC-адресам):\n"
            + "\n".join(lines))


def _find_intruders() -> tuple[list[dict], list[dict]]:
    trusted = _load_trusted()
    t_ips = set(trusted.get("trusted_ips", []))
    t_macs = {m.lower() for m in trusted.get("trusted_macs", [])}
    devices = _scan_devices()
    intruders = []
    for d in devices:
        if d["is_self"] or d["is_gateway"]:
            continue
        if d["ip"] in t_ips:
            continue
        if d["mac"] != "?" and d["mac"] in t_macs:
            continue
        intruders.append(d)
    return devices, intruders


def _format_intruders(intruders: list[dict]) -> str:
    if not intruders:
        return "Чужих устройств не найдено — все подключённые в доверенном списке."
    lines = [f"  {d['ip']:<15} {d['mac']:<18} {d['hostname']}" for d in intruders]
    return (
        f"Обнаружено {len(intruders)} устройств вне доверенного списка "
        f"(возможные «нахлебники»):\n" + "\n".join(lines) +
        "\nЕсли это не ваши устройства — выполните action='guard' для блокировки "
        "или добавьте их в доверенные (action='trust', ip=...)."
    )


def _optimize() -> str:
    tips = [
        "1. 5 ГГц вместо 2.4 ГГц: на близком расстоянии даёт заметно больше скорости.",
        "2. Канал Wi-Fi: на 2.4 ГГц используйте 1/6/11, выбирайте наименее загруженный.",
        "3. Расположение роутера: выше и по центру, без стен/металла/микроволновки рядом.",
        "4. Закройте «прожорливые» процессы (торренты, облачная синхронизация, обновления).",
        "5. Смените DNS на самый быстрый (action='dns') — ускоряет отклик сайтов.",
        "6. Проверьте «нахлебников» (action='intruders') — чужие устройства крадут канал.",
        "7. Обновите драйвер Wi-Fi-адаптера и прошивку роутера.",
        "8. Кабель (Ethernet) всегда стабильнее и быстрее Wi-Fi для тяжёлых задач.",
    ]
    return ("Честные способы ускорить Wi-Fi (софт не повышает физическую скорость канала):\n"
            + "\n".join(tips))


def _guard(do_block: bool = False) -> str:
    devices, intruders = _find_intruders()
    if not intruders:
        return f"Защита: проверено {len(devices)} устройств, чужих нет. Сеть чистая."
    if not do_block:
        return _format_intruders(intruders) + "\n\nДля блокировки вызовите action='guard', block=true."
    blocked, failed = [], []
    for d in intruders:
        res = block_threat_ip(d["ip"])
        (blocked if "blocked" in res else failed).append(d["ip"])
    log_security_event("guard_block", f"blocked={blocked}", severity="HIGH",
                       source="network_guardian", category="security")
    msg = f"Заблокировано {len(blocked)} чужих устройств: {', '.join(blocked)}." if blocked else ""
    if failed:
        msg += f" Не удалось заблокировать: {', '.join(failed)} (нужны права администратора)."
    return msg or "Блокировка не выполнена."


def _trust(ip: str = "", mac: str = "") -> str:
    if not ip and not mac:
        return "Укажите ip и/или mac устройства, которое нужно добавить в доверенные."
    data = _load_trusted()
    data.setdefault("trusted_ips", [])
    data.setdefault("trusted_macs", [])
    added = []
    if ip and ip not in data["trusted_ips"]:
        data["trusted_ips"].append(ip)
        added.append(ip)
    if mac:
        mac_l = mac.lower().replace("-", ":")
        if mac_l not in [m.lower() for m in data["trusted_macs"]]:
            data["trusted_macs"].append(mac_l)
            added.append(mac_l)
    _save_trusted(data)
    return f"Добавлено в доверенные: {', '.join(added)}." if added else "Это устройство уже в доверенных."


def _report() -> str:
    wifi = _wifi_info()
    speed = _speed_test()
    devices, intruders = _find_intruders()
    guard = (f"Чужих устройств: {len(intruders)}." if intruders else "Чужих устройств нет.")
    return (
        "=== Отчёт сетевого стража ===\n"
        f"{wifi}\n"
        f"{speed}\n"
        f"Устройств в сети: {len(devices)}. {guard}\n"
        "Команды: speed | wifi | dns | scan | intruders | guard | optimize | trust"
    )


def network_guardian_action(parameters: dict | None = None, player=None, **kwargs) -> str:
    parameters = parameters or {}
    action = str(parameters.get("action", "report")).strip().lower()

    if action in {"speed", "speedtest", "speed_test"}:
        return _speed_test()
    if action in {"wifi", "signal"}:
        return _wifi_info()
    if action in {"dns", "dns_benchmark"}:
        return _dns_benchmark()
    if action == "scan":
        return _format_scan(_scan_devices())
    if action in {"intruders", "strangers"}:
        _, intruders = _find_intruders()
        return _format_intruders(intruders)
    if action in {"guard", "protect", "defend"}:
        return _guard(do_block=bool(parameters.get("block", False)))
    if action in {"optimize", "boost", "improve"}:
        return _optimize()
    if action == "trust":
        return _trust(str(parameters.get("ip", "")).strip(), str(parameters.get("mac", "")).strip())
    if action in {"report", "status", "all"}:
        return _report()

    return ("Неизвестное действие. Доступно: report, speed, wifi, dns, scan, "
            "intruders, guard, optimize, trust.")
