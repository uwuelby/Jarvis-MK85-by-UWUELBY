"""
Jarvis 24/7 Network Security Monitor
- Continuous network monitoring
- New device detection
- Port scanning detection
- DNS hijack detection
- ARP spoofing detection
- Threat logging
"""

import subprocess
import socket
import threading
import time
import json
import ipaddress
from pathlib import Path
from datetime import datetime
from typing import Callable, Optional
from actions.security_events import log_security_event

BASE_DIR    = Path(__file__).resolve().parent.parent
MONITOR_DIR = BASE_DIR / "network_monitor"
MONITOR_DIR.mkdir(exist_ok=True)
KNOWN_DEVICES_FILE  = MONITOR_DIR / "known_devices.json"
THREAT_LOG_FILE     = MONITOR_DIR / "threats.log"
MONITOR_CONFIG_FILE = MONITOR_DIR / "config.json"

_monitor_thread  = None
_monitor_running = False
_alert_callback: Optional[Callable] = None
_known_devices   = {}
_threat_count    = 0

def _load_known_devices():
    global _known_devices
    if KNOWN_DEVICES_FILE.exists():
        try:
            _known_devices = json.loads(KNOWN_DEVICES_FILE.read_text())
        except Exception:
            _known_devices = {}

def _save_known_devices():
    KNOWN_DEVICES_FILE.write_text(
        json.dumps(_known_devices, ensure_ascii=False, indent=2)
    )

def _log_threat(threat_type: str, details: str, severity: str = "MEDIUM"):
    global _threat_count
    _threat_count += 1
    entry = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [{severity}] {threat_type}: {details}\n"
    with open(str(THREAT_LOG_FILE), "a", encoding="utf-8") as f:
        f.write(entry)
    log_security_event(
        threat_type,
        details,
        severity=severity,
        source="network_monitor",
        category="security",
    )
    print(f"[NET-MONITOR] [ALERT] {entry.strip()}")

def _alert(message: str):
    """Log a security issue without injecting it as a Jarvis user command."""
    global _alert_callback
    config = _load_monitor_config()
    if _alert_callback and config.get("send_alerts_to_jarvis", False):
        try:
            _alert_callback(f"Предупреждение безопасности: {message}")
        except Exception:
            pass
    print(f"[NET-MONITOR] [WARN] ALERT: {message}")


def _load_monitor_config() -> dict:
    defaults = {"send_alerts_to_jarvis": False}
    try:
        if MONITOR_CONFIG_FILE.exists():
            data = json.loads(MONITOR_CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {**defaults, **data}
    except Exception:
        pass
    return defaults

# ── Network scanning ──────────────────────────────────────────────────────────
def _get_local_network() -> str:
    """Get local network prefix"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        parts = local_ip.rsplit(".", 1)
        return f"{parts[0]}."
    except Exception:
        return "192.168.1."

def _get_local_ip() -> str:
    """Get the current host IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception:
        return "127.0.0.1"


def _quick_scan_network(prefix: str) -> dict:
    """Quickly scan network for devices"""
    devices = {}
    threads = []
    lock    = threading.Lock()

    def _check_host(ip: str):
        try:
            import sys
            is_windows = sys.platform == "win32"
            cmd_args = ["ping", "-n" if is_windows else "-c", "1", 
                       "-w" if is_windows else "-W", "500", ip]
            result = subprocess.run(
                cmd_args,
                capture_output=True, timeout=2
            )
            if result.returncode == 0:
                try:
                    hostname = socket.gethostbyaddr(ip)[0]
                except Exception:
                    hostname = "unknown"
                with lock:
                    devices[ip] = {"hostname": hostname, "last_seen": datetime.now().isoformat()}
        except Exception:
            pass

    for i in range(1, 255):
        ip = f"{prefix}{i}"
        t  = threading.Thread(target=_check_host, args=(ip,), daemon=True)
        threads.append(t)
        t.start()
        if len(threads) % 50 == 0:
            for th in threads[-50:]:
                th.join(timeout=1)

    for t in threads:
        t.join(timeout=1)

    return devices

def _check_internet_connectivity() -> dict:
    """Check internet connectivity"""
    test_hosts = [
        ("8.8.8.8",       53,  "Google DNS"),
        ("1.1.1.1",       53,  "Cloudflare"),
        ("208.67.222.222", 53, "OpenDNS"),
    ]
    results = {}
    for host, port, name in test_hosts:
        try:
            start = time.time()
            s = socket.create_connection((host, port), timeout=3)
            latency = round((time.time() - start) * 1000)
            s.close()
            results[name] = {"status": "ok", "latency_ms": latency}
        except Exception:
            results[name] = {"status": "unreachable", "latency_ms": -1}
    return results

def _check_dns_hijack() -> bool:
    """Detect obvious DNS hijacking without relying on brittle public IP prefixes."""
    known_domains = ["google.com", "cloudflare.com", "github.com"]
    suspicious = []
    for domain in known_domains:
        try:
            ip = socket.gethostbyname(domain)
            parsed = ipaddress.ip_address(ip)
            if (
                parsed.is_private
                or parsed.is_loopback
                or parsed.is_link_local
                or parsed.is_multicast
                or parsed.is_reserved
                or parsed.is_unspecified
            ):
                suspicious.append(f"{domain} resolves to suspicious address {ip}")
        except Exception:
            pass
    if suspicious:
        _log_threat("DNS_HIJACK", "; ".join(suspicious), "HIGH")
        return True
    return False

def _check_open_ports() -> list:
    """Check for suspicious open ports"""
    # REMOVED: 8888 (used for disabled phone connection previously)
    suspicious_ports = [4444, 5555, 6666, 7777, 9999,
                        1337, 31337, 12345, 54321, 4321]
    open_ports = []
    for port in suspicious_ports:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.3)
            result = s.connect_ex(("127.0.0.1", port))
            s.close()
            if result == 0:
                open_ports.append(port)
        except Exception:
            pass
    return open_ports

def _check_arp_spoofing() -> bool:
    """Detect ARP spoofing"""
    try:
        import sys
        if sys.platform == "win32":
            r = subprocess.run("arp -a", shell=True, capture_output=True, text=True, timeout=5)
        else:
            r = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=5)

        mac_to_ips = {}
        for line in r.stdout.split("\n"):
            parts = line.split()
            if len(parts) >= 2:
                ip  = parts[0].strip("()")
                mac = parts[-1] if sys.platform != "win32" else (parts[1] if len(parts) > 1 else "")
                if mac and mac != "ff:ff:ff:ff:ff:ff" and ":" in mac:
                    if mac not in mac_to_ips:
                        mac_to_ips[mac] = []
                    mac_to_ips[mac].append(ip)

        for mac, ips in mac_to_ips.items():
            if len(ips) > 3:
                _log_threat("ARP_SPOOF",
                    f"MAC {mac} has {len(ips)} IPs: {', '.join(ips[:5])}", "HIGH")
                return True
    except Exception:
        pass
    return False

def _get_active_connections() -> list:
    """Get active network connections"""
    try:
        import psutil
        connections = []
        suspicious_ports = {4444, 1337, 31337, 5555, 6666, 7777}
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "ESTABLISHED":
                raddr = conn.raddr
                if raddr:
                    info = {
                        "local":  f"{conn.laddr.ip}:{conn.laddr.port}",
                        "remote": f"{raddr.ip}:{raddr.port}",
                        "pid":    conn.pid,
                    }
                    if raddr.port in suspicious_ports:
                        info["suspicious"] = True
                        _log_threat("SUSPICIOUS_PORT",
                            f"Connection to {raddr.ip}:{raddr.port}", "HIGH")
                    connections.append(info)
        return connections
    except ImportError:
        return []

# ── Main monitoring loop ──────────────────────────────────────────────────────
def _monitor_loop():
    global _monitor_running, _known_devices

    _load_known_devices()
    prefix       = _get_local_network()
    scan_cycle   = 0

    print(f"[NET-MONITOR] [NET] Monitoring started. Network: {prefix}0/24")

    while _monitor_running:
        scan_cycle += 1

        try:
            # ── Every cycle: ──────────────────────────────────
            # 1. Internet connectivity
            conn = _check_internet_connectivity()
            unreachable = [k for k, v in conn.items() if v["status"] != "ok"]
            if len(unreachable) == len(conn):
                _alert("Internet connection lost! All DNS servers unreachable.")
                _log_threat("NET_DOWN", "All internet checks failed", "CRITICAL")

            # 2. Suspicious ports
            sus_ports = _check_open_ports()
            if sus_ports:
                _alert(f"Suspicious ports open on localhost: {sus_ports}")
                _log_threat("OPEN_PORTS", f"Ports: {sus_ports}", "HIGH")

            # 3. Active connections
            connections = _get_active_connections()
            sus_conn    = [c for c in connections if c.get("suspicious")]
            if sus_conn:
                for c in sus_conn:
                    _alert(f"Suspicious connection: {c['remote']}")

            # ── Every 5 cycles: ───────────────────────────────
            if scan_cycle % 5 == 0:
                # 4. Network scan for new devices
                current_devices = _quick_scan_network(prefix)
                new_devices = {ip: info for ip, info in current_devices.items()
                               if ip not in _known_devices}

                if new_devices and _known_devices:
                    for ip, info in new_devices.items():
                        msg = f"New device on network: {ip} ({info.get('hostname','unknown')})"
                        _alert(msg)
                        _log_threat("NEW_DEVICE", msg, "LOW")

                _known_devices.update(current_devices)
                _save_known_devices()

                # 5. ARP spoofing
                if _check_arp_spoofing():
                    _alert("ARP spoofing detected!")

                # 6. DNS hijacking (every 15 cycles)
                if scan_cycle % 15 == 0:
                    if _check_dns_hijack():
                        _alert("Обнаружен возможный DNS hijacking.")

        except Exception as e:
            print(f"[NET-MONITOR] Error in cycle {scan_cycle}: {e}")

        # Wait 60 seconds with 1-second granularity for shutdown
        for _ in range(60):
            if not _monitor_running:
                break
            time.sleep(1)

    print("[NET-MONITOR] [STOP] Monitoring stopped.")

# ── Public API ───────────────────────────────────────────────────────────────
def start_network_monitor(alert_callback: Callable = None):
    global _monitor_thread, _monitor_running, _alert_callback

    if _monitor_running:
        return "Network monitor already running."

    _alert_callback = alert_callback
    _monitor_running = True
    _monitor_thread  = threading.Thread(target=_monitor_loop, daemon=True)
    _monitor_thread.start()
    return "24/7 network monitor activated. I'll alert you of any threats."

def stop_network_monitor():
    global _monitor_running
    _monitor_running = False
    return "Network monitor stopped."

def get_monitor_status() -> str:
    prefix      = _get_local_network()
    conn        = _check_internet_connectivity()
    online      = [k for k, v in conn.items() if v["status"] == "ok"]
    latencies   = [v["latency_ms"] for v in conn.values() if v["latency_ms"] > 0]
    avg_latency = round(sum(latencies) / len(latencies)) if latencies else -1
    device_count = len(_known_devices)
    return (
        f"Network: {prefix}0/24 | "
        f"Internet: {'✅' if online else '❌'} ({avg_latency}ms avg) | "
        f"Known devices: {device_count} | "
        f"Threats logged: {_threat_count} | "
        f"Monitor: {'🟢 Active' if _monitor_running else '🔴 Stopped'}"
    )

def get_threat_log(last_n: int = 20) -> str:
    if not THREAT_LOG_FILE.exists():
        return "No threats logged yet."
    lines = THREAT_LOG_FILE.read_text(encoding='utf-8').strip().split('\n')
    recent = lines[-last_n:] if len(lines) > last_n else lines
    return '\n'.join(recent) if recent else "No threats."

def block_threat_ip(ip: str) -> str:
    """Block IP in firewall"""
    try:
        import sys
        if sys.platform == "win32":
            cmd = f'netsh advfirewall firewall add rule name="JARVIS_BLOCK_{ip}" dir=in action=block remoteip={ip}'
        else:
            cmd = f"sudo iptables -I INPUT -s {ip} -j DROP"
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        _log_threat("BLOCKED", f"IP {ip} blocked", "INFO")
        return f"IP {ip} blocked in firewall."
    except Exception as e:
        return f"Block failed: {e}"


def block_connected_devices(all_devices: bool = False) -> str:
    """Block devices currently seen on the local network."""
    _load_known_devices()
    local_ip = _get_local_ip()
    prefix = _get_local_network()
    current_devices = _quick_scan_network(prefix)
    if not current_devices:
        return "No devices found on local network to block."

    gateway_ips = {f"{prefix}1", f"{prefix}254"}
    excluded_ips = {local_ip, "127.0.0.1"} | gateway_ips

    if all_devices or not _known_devices:
        candidates = [ip for ip in current_devices if ip not in excluded_ips]
    else:
        candidates = [ip for ip in current_devices if ip not in excluded_ips and ip not in _known_devices]

    if not candidates:
        return "No appropriate devices found to block. Either all discovered devices are known or there are no devices beyond the host and gateway." 

    blocked = []
    failed = []
    for ip in sorted(candidates):
        result = block_threat_ip(ip)
        if result.startswith("IP ") and "blocked" in result:
            blocked.append(ip)
        else:
            failed.append(f"{ip}: {result}")

    summary = []
    if blocked:
        summary.append(f"Blocked {len(blocked)} device(s): {', '.join(blocked[:10])}.")
    if failed:
        summary.append(f"Failed to block {len(failed)} device(s): {failed[:5]}")
    return " ".join(summary)


def network_monitor_action(parameters: dict, player=None, **kwargs) -> str:
    action   = parameters.get("action", "status").lower()
    ip       = parameters.get("ip", "")
    speak_fn = kwargs.get("speak")

    if action == "start":
        return start_network_monitor(
            alert_callback=speak_fn if speak_fn else None
        )
    elif action == "stop":
        return stop_network_monitor()
    elif action == "status":
        return get_monitor_status()
    elif action == "threats":
        n = parameters.get("last_n", 20)
        return get_threat_log(n)
    elif action == "scan":
        prefix  = _get_local_network()
        devices = _quick_scan_network(prefix)
        if devices:
            lines = [f"  {ip}: {info.get('hostname','?')}" for ip, info in list(devices.items())[:20]]
            return f"Found {len(devices)} devices:\n" + '\n'.join(lines)
        return "No devices found on local network."
    elif action == "block":
        if ip:
            return block_threat_ip(ip)
        return "Please specify an IP to block."
    elif action == "block_connected":
        all_devices = bool(parameters.get("all_devices", False))
        return block_connected_devices(all_devices=all_devices)
    elif action == "check_dns":
        hijacked = _check_dns_hijack()
        return ("Возможный DNS hijacking обнаружен." if hijacked
                else "DNS работает нормально.")
    elif action == "check_ports":
        sus = _check_open_ports()
        return (f"⚠️ Suspicious ports open: {sus}" if sus
                else "✅ No suspicious ports detected.")
    elif action == "connections":
        conns = _get_active_connections()
        if not conns:
            return "No active connections."
        lines = [f"  {c['local']} → {c['remote']}" + (" ⚠️" if c.get("suspicious") else "")
                 for c in conns[:15]]
        return f"Active connections ({len(conns)}):\n" + '\n'.join(lines)

    return "Network monitor action processed."
