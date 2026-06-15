"""
JARVIS MK37 - Interactive Menu System
Display QR code, status, and commands while JARVIS is running
"""

import asyncio
import sys
from pathlib import Path

async def display_menu(auto_host, c2_server, security_guard):
    """Interactive menu for JARVIS control"""
    
    try:
        while True:
            # Clear screen (Windows/Unix compatible)
            print("\033[2J\033[H" if sys.platform != "win32" else "cls")
            
            # Display menu
            border = "═" * 70
            print(f"\n{border}")
            print(f"║ {'JARVIS MK37 - INTERACTIVE MENU':^68}║")
            print(border)
            print(f"║")
            print(f"║  📊 SYSTEM STATUS")
            print(f"║  ├─ Auto-Host: {auto_host.local_ip}:{auto_host.port}")
            print(f"║  ├─ Access Token: {auto_host.access_token}")
            print(f"║  ├─ Connected Devices: {len(auto_host.connected_clients)}")
            print(f"║  └─ C2 Server: Port 9999 (Active)")
            print(f"║")
            print(f"║  🎯 MENU OPTIONS:")
            print(f"║  [1] Show QR Code")
            print(f"║  [2] Show Connection Info")
            print(f"║  [3] Connected Devices")
            print(f"║  [4] System Status")
            print(f"║  [5] Memory Info")
            print(f"║  [6] Help")
            print(f"║  [7] Все функции Jarvis (русский список)")
            print(f"║  [Q] Quit JARVIS")
            print(f"║")
            print(border)
            print()
            
            # Get user input
            choice = input("Enter choice [1-7, Q]: ").strip().upper()
            
            if choice == "1":
                # Show QR Code
                display_qr(auto_host)
                input("\nPress Enter to continue...")
            
            elif choice == "2":
                # Show Connection Info
                display_connection_info(auto_host)
                input("\nPress Enter to continue...")
            
            elif choice == "3":
                # Show Connected Devices
                display_connected_devices(auto_host)
                input("\nPress Enter to continue...")
            
            elif choice == "4":
                # Show System Status
                display_system_status(auto_host)
                input("\nPress Enter to continue...")
            
            elif choice == "5":
                # Show Memory Info
                from .memory import memory
                display_memory_info(memory)
                input("\nPress Enter to continue...")
            
            elif choice == "6":
                # Show Help
                display_help()
                input("\nPress Enter to continue...")
            elif choice == "7":
                display_all_functions()
                input("\nPress Enter to continue...")
            
            elif choice == "Q":
                print("\n⚠️  JARVIS shutting down...")
                return True
            
            else:
                print("❌ Invalid choice. Please try again.")
                await asyncio.sleep(2)
    
    except KeyboardInterrupt:
        return True
    except Exception as e:
        print(f"Menu error: {e}")
        return False

def display_qr(auto_host):
    """Display current QR code"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'📱 JARVIS QR CODE - Scan with Phone Camera':^68}║")
    print(border)
    print(f"║")
    
    connection_string = f"jarvis://{auto_host.local_ip}:{auto_host.port}?token={auto_host.access_token}"
    ascii_qr = auto_host._generate_qr_code(connection_string)
    
    for line in ascii_qr.split("\n"):
        if line.strip():
            print(f"║  {line}")
    
    print(f"║")
    print(f"║  Connection String:")
    print(f"║  {connection_string}")
    print(f"║")
    print(border)
def display_all_functions():
    """Display full Jarvis function list in Russian."""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'💡 ВСЕ ФУНКЦИИ JARVIS':^68}║")
    print(border)
    print(f"║")
    print(f"║  • Управление компьютером: запуск приложений, открытие файлов, управление окнами,")
    print(f"║    перезагрузка, выключение, регулировка звука и системные команды.")
    print(f"║  • Сетевой мониторинг: состояние сети, подключенные устройства, 24/7 мониторинг.")
    print(f"║  • Kali-инструменты: nmap, hydra, sqlmap, gobuster, nikto, поиск уязвимостей,")
    print(f"║    удаленное выполнение команд через SSH/WSL.")
    print(f"║  • OSINT и разведка: whois, DNS/HTTP информация, passive reconnaissance, сбор данных.")
    print(f"║  • Погода: текущий прогноз, температура, ветер, условия на улице.")
    print(f"║  • Напоминания: сохранить задачу, установить напоминание, управлять списком задач.")
    print(f"║  • Управление файлами: просмотр, создание, удаление, поиск и редактирование файлов.")
    print(f"║  • Браузер и интернет: открытие сайтов, поиск в интернете, управление браузером.")
    print(f"║  • YouTube: поиск видео, запуск и управление воспроизведением.")
    print(f"║  • Камера/зрение: активация камеры, описание сцены, обнаружение лица и события.")
    print(f"║  • Голосовые и текстовые команды: общение с Jarvis, остановка, продолжение, команда 'Jarvis'.")
    print(f"║  • Память и обучение: запоминание фактов, контекст беседы, офлайн dreaming и самообучение.")
    print(f"║  • Автоматизация: сценарии браузера, выполнение макросов и автоматическая обработка задач.")
    print(f"║  • Дополнительные функции: системные настройки, разработка кода, генерация скриптов,")
    print(f"║    удаленное управление and AI bridge (если доступно).")
    print(f"║")
    print(f"║  Чтобы начать, говорите команду на русском или английском, например:")
    print(f"║    'Jarvis, открой браузер', 'Jarvis, запусти nmap', 'Jarvis, напомни мне завтра'.")
    print(f"║")
    print(border)
def display_connection_info(auto_host):
    """Display connection information"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'🔗 CONNECTION INFORMATION':^68}║")
    print(border)
    print(f"║")
    print(f"║  Server Configuration:")
    print(f"║  ├─ Local IP Address: {auto_host.local_ip}")
    print(f"║  ├─ Server Port: {auto_host.port}")
    print(f"║  ├─ Access Token: {auto_host.access_token}")
    print(f"║  └─ Connection String: jarvis://{auto_host.local_ip}:{auto_host.port}?token={auto_host.access_token}")
    print(f"║")
    print(f"║  Python Client Connection:")
    print(f"║  python integration/host_client.py {auto_host.local_ip} {auto_host.port} {auto_host.access_token}")
    print(f"║")
    print(border)

def display_connected_devices(auto_host):
    """Display connected devices"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'📱 CONNECTED DEVICES':^68}║")
    print(border)
    print(f"║")
    
    if not auto_host.connected_clients:
        print(f"║  No devices connected")
    else:
        for i, client in enumerate(auto_host.connected_clients, 1):
            print(f"║  Device {i}:")
            print(f"║  ├─ ID: {client['id']}")
            print(f"║  ├─ Address: {client['address']}")
            print(f"║  └─ Connected: {client['connected_at']}")
    
    print(f"║")
    print(border)

def display_system_status(auto_host):
    """Display system status"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'⚙️  SYSTEM STATUS':^68}║")
    print(border)
    print(f"║")
    
    status = auto_host.get_status()
    print(f"║  Auto-Host Server:")
    print(f"║  ├─ Status: Active ✅")
    print(f"║  ├─ IP: {status['local_ip']}")
    print(f"║  ├─ Port: {status['port']}")
    print(f"║  ├─ Token: {status['access_token']}")
    print(f"║  └─ Connected Clients: {status['connected_clients']}")
    print(f"║")
    print(f"║  Other Services:")
    print(f"║  ├─ C2 Server: Port 9999 ✅")
    print(f"║  ├─ Security Guard: Active ✅")
    print(f"║  ├─ Tor Scanner: Running ✅")
    print(f"║  └─ Automation Engine: Ready ✅")
    print(f"║")
    print(border)

def display_memory_info(memory):
    """Display memory information"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'💾 MEMORY INFORMATION':^68}║")
    print(border)
    print(f"║")
    
    pending_tasks = memory.get_pending_tasks()
    recent_threats = memory.get_recent_threats(5)
    connections = memory.get_connections(5)
    
    print(f"║  Pending Tasks: {len(pending_tasks)}")
    for task in pending_tasks[:3]:
        print(f"║  ├─ {task.get('task', 'Unknown')[:50]}")
    
    print(f"║")
    print(f"║  Recent Threats: {len(recent_threats)}")
    for threat in recent_threats[:3]:
        print(f"║  ├─ {threat.get('type', 'Unknown')}: {threat.get('severity', 'INFO')}")
    
    print(f"║")
    print(f"║  Recent Connections: {len(connections)}")
    for conn in connections[:3]:
        print(f"║  ├─ {conn.get('client_id', 'Unknown')}: {conn.get('action', 'Unknown')}")
    
    print(f"║")
    print(border)

def display_help():
    """Display help information"""
    border = "═" * 70
    print(f"\n{border}")
    print(f"║ {'📚 HELP & INFORMATION':^68}║")
    print(border)
    print(f"║")
    print(f"║  JARVIS MK37 V3.0 - Auto-Host System")
    print(f"║")
    print(f"║  🔹 To Connect from Phone/Another Device:")
    print(f"║     1. Scan the QR code from Menu Option [1]")
    print(f"║     2. OR use Python client:")
    print(f"║        python host_client.py IP PORT TOKEN")
    print(f"║")
    print(f"║  🔹 Connection Methods:")
    print(f"║     • QR Code Scanner (easiest)")
    print(f"║     • Python host_client.py (recommended)")
    print(f"║     • HTTP API (port 8000)")
    print(f"║     • C2 Server (port 9999)")
    print(f"║")
    print(f"║  🔹 Features:")
    print(f"║     • Token-based authentication")
    print(f"║     • Encrypted connections (Fernet)")
    print(f"║     • QR code auto-refresh (every 1 minute)")
    print(f"║     • Persistent memory (JSON)")
    print(f"║     • 24/7 Security monitoring")
    print(f"║     • Tor IP rotation")
    print(f"║")
    print(border)
