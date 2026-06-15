def generate_code(command: str) -> str:
    lower_command = command.lower()

    def contains(*keywords: str) -> bool:
        return any(keyword in lower_command for keyword in keywords)

    if contains("атак", "attack", "exploit", "payload", "penetration", "pentest"):
        disclaimer = (
            "Builder module: предоставляю только пример кода для авторизованного тестирования. "
            "Используйте этот скрипт только на собственных системах или с разрешения владельца.\n\n"
        )
    else:
        disclaimer = ""

    if contains("порт", "порта", "порты", "port", "ports"):
        return (
            disclaimer +
            "Python port scanner:\n"
            "import socket\n"
            "import sys\n"
            "from concurrent.futures import ThreadPoolExecutor\n\n"
            "def scan_port(host, port, timeout=1.0):\n"
            "    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:\n"
            "        sock.settimeout(timeout)\n"
            "        try:\n"
            "            sock.connect((host, port))\n"
            "            return True\n"
            "        except (socket.timeout, ConnectionRefusedError, OSError):\n"
            "            return False\n\n"
            "def scan_ports(host, start_port, end_port, timeout=1.0, workers=64):\n"
            "    ports = range(start_port, end_port + 1)\n"
            "    open_ports = []\n"
            "    with ThreadPoolExecutor(max_workers=workers) as executor:\n"
            "        futures = {executor.submit(scan_port, host, port, timeout): port for port in ports}\n"
            "        for future in futures:\n"
            "            if future.result():\n"
            "                open_ports.append(futures[future])\n"
            "    return sorted(open_ports)\n\n"
            "if __name__ == '__main__':\n"
            "    if len(sys.argv) < 2:\n"
            "        print('Usage: python port_scan.py <host> [start_port] [end_port]')\n"
            "        sys.exit(1)\n"
            "    host = sys.argv[1]\n"
            "    start_port = int(sys.argv[2]) if len(sys.argv) > 2 else 1\n"
            "    end_port = int(sys.argv[3]) if len(sys.argv) > 3 else 1024\n"
            "    open_ports = scan_ports(host, start_port, end_port)\n"
            "    print('Open ports:', open_ports)\n"
        )

    if contains("сеть", "network", "сканирован", "сканирование", "scan", "сканер", "сети", "subnet", "cidr"):
        return (
            disclaimer +
            "Python network scanner:\n"
            "import socket\n"
            "import sys\n"
            "from ipaddress import ip_network\n"
            "from concurrent.futures import ThreadPoolExecutor\n\n"
            "def scan_host(host, ports=(80, 443), timeout=1.0):\n"
            "    open_ports = []\n"
            "    for port in ports:\n"
            "        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:\n"
            "            sock.settimeout(timeout)\n"
            "            try:\n"
            "                sock.connect((host, port))\n"
            "                open_ports.append(port)\n"
            "            except (socket.timeout, ConnectionRefusedError, OSError):\n"
            "                pass\n"
            "    return open_ports\n\n"
            "def scan_network(network_cidr, ports=(80, 443), timeout=1.0, workers=32):\n"
            "    hosts = [str(ip) for ip in ip_network(network_cidr).hosts()]\n"
            "    results = {}\n"
            "    with ThreadPoolExecutor(max_workers=workers) as executor:\n"
            "        futures = {executor.submit(scan_host, host, ports, timeout): host for host in hosts}\n"
            "        for future in futures:\n"
            "            host = futures[future]\n"
            "            open_ports = future.result()\n"
            "            if open_ports:\n"
            "                results[host] = open_ports\n"
            "    return results\n\n"
            "if __name__ == '__main__':\n"
            "    if len(sys.argv) < 2:\n"
            "        print('Usage: python network_scan.py <network_cidr>')\n"
            "        sys.exit(1)\n"
            "    network_cidr = sys.argv[1]\n"
            "    results = scan_network(network_cidr)\n"
            "    for host, ports in results.items():\n"
            "        print(f'{host}: open ports {ports}')\n"
        )

    if contains("защит", "security", "defense", "defence", "firewall", "интруз", "ids", "monitor", "kali", "linux"): 
        return (
            disclaimer +
            "Python security helper for Kali Linux:\n"
            "import socket\n"
            "import subprocess\n"
            "import time\n"
            "import sys\n\n"
            "def get_active_connections():\n"
            "    result = subprocess.run(['ss', '-tunlp'], capture_output=True, text=True)\n"
            "    return result.stdout\n\n"
            "def scan_local_ports(host='127.0.0.1', ports=None, timeout=1.0):\n"
            "    if ports is None:\n"
            "        ports = [22, 80, 443, 3306, 8080]\n"
            "    open_ports = []\n"
            "    for port in ports:\n"
            "        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:\n"
            "            sock.settimeout(timeout)\n"
            "            try:\n"
            "                sock.connect((host, port))\n"
            "                open_ports.append(port)\n"
            "            except (socket.timeout, ConnectionRefusedError, OSError):\n"
            "                pass\n"
            "    return open_ports\n\n"
            "def monitor_changes(interval=30):\n"
            "    previous = get_active_connections()\n"
            "    while True:\n"
            "        time.sleep(interval)\n"
            "        current = get_active_connections()\n"
            "        if current != previous:\n"
            "            print('Active connection state changed:')\n"
            "            print(current)\n"
            "            previous = current\n\n"
            "if __name__ == '__main__':\n"
            "    print('Local security helper running...')\n"
            "    print('Open local ports:', scan_local_ports())\n"
            "    if len(sys.argv) > 1 and sys.argv[1] == 'monitor':\n"
            "        monitor_changes()\n"
        )

    if contains("атакующ", "атакующий", "attack", "exploit", "payload", "pentest"):
        return (
            disclaimer +
            "Python pentest helper:\n"
            "import subprocess\n"
            "import sys\n\n"
            "def run_nmap(target):\n"
            "    cmd = ['nmap', '-sV', '-oN', 'scan.txt', target]\n"
            "    subprocess.run(cmd, check=False)\n\n"
            "if __name__ == '__main__':\n"
            "    if len(sys.argv) != 2:\n"
            "        print('Usage: python attack_helper.py <target>')\n"
            "        sys.exit(1)\n"
            "    run_nmap(sys.argv[1])\n"
        )

    if contains("аккаунт", "account", "gmail", "google", "гугл", "почта", "email", "e-mail") and contains("создай", "создать", "make", "create", "register", "зарегистр", "signup", "sign up"):
        return (
            "Builder module: автоматизация создания Google аккаунта не поддерживается. "
            "Google требует проверку и защиту от автоматизации, поэтому Jarvis может открыть страницу регистрации, но не завершить процесс самостоятельно.\n\n"
            "Пример кода:\n"
            "from actions.browser_control import browser_control\n\n"
            "def open_google_signup():\n"
            "    params = {'action': 'go_to', 'url': 'https://accounts.google.com/signup'}\n"
            "    print(browser_control(params))\n\n"
            "if __name__ == '__main__':\n"
            "    open_google_signup()"
        )

    if contains("веб", "web", "flask", "django", "сервер"):
        return (
            disclaimer +
            "Python Flask web server:\n"
            "from flask import Flask, request, jsonify\n\n"
            "app = Flask(__name__)\n\n"
            "@app.route('/')\n"
            "def index():\n"
            "    return jsonify({'status': 'ok', 'message': 'Hello from Flask'})\n\n"
            "if __name__ == '__main__':\n"
            "    app.run(host='0.0.0.0', port=5000, debug=False)\n"
        )

    return (
        "Builder module: готов генерировать Python-скрипты. "
        "Уточните задачу, например 'создай python скрипт для сканирования порта' или "
        "'создай python скрипт для сканирования сети'."
    )
