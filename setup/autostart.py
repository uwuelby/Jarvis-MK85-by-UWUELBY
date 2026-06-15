"""
JARVIS MK85 Autostart Manager
- Windows: Registry + Task Scheduler + Startup folder
- Linux: systemd service + .desktop file
"""

import subprocess
import sys
import os
from pathlib import Path

# Paths
BASE_DIR    = Path(__file__).resolve().parent.parent
PYTHON_EXE  = sys.executable
MAIN_PY     = BASE_DIR / "main.py"
WATCHDOG_PY = BASE_DIR / "setup" / "background_launcher.py"
IS_WINDOWS  = sys.platform == "win32"
PYTHONW_EXE = Path(PYTHON_EXE).with_name("pythonw.exe") if IS_WINDOWS else Path(PYTHON_EXE)
APP_NAME    = "JarvisMK85"
OLD_APP_NAME = "JarvisMK37"
BACKGROUND_ARGS = "--background"

def setup_windows_autostart():
    """Windows autostart: Registry + Task Scheduler + Startup folder"""
    launch_exe = str(PYTHONW_EXE if PYTHONW_EXE.exists() else Path(PYTHON_EXE))
    launch_cmd = f'"{launch_exe}" "{WATCHDOG_PY}"'
    
    # 1. Registry autostart
    try:
        import winreg
        key = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run"
        )
        try:
            winreg.DeleteValue(key, OLD_APP_NAME)
        except Exception:
            pass
        winreg.SetValueEx(
            key, APP_NAME, 0, winreg.REG_SZ,
            launch_cmd
        )
        winreg.CloseKey(key)
        print("[OK] Registry autostart set.")
    except Exception as e:
        print(f"[WARN] Registry autostart: {e}")

    # 2. Startup folder shortcut
    try:
        startup = Path(os.environ.get("APPDATA", "")) / "Microsoft\\Windows\\Start Menu\\Programs\\Startup"
        startup.mkdir(parents=True, exist_ok=True)
        old_bat = startup / "Jarvis_MK37.bat"
        if old_bat.exists():
            old_bat.unlink()
        bat_file = startup / "Jarvis_MK85.bat"
        bat_file.write_text(f'@echo off\nstart "" {launch_cmd}\n', encoding="utf-8")
        print(f"[OK] Startup folder: {bat_file}")
    except Exception as e:
        print(f"[WARN] Startup folder: {e}")

    # 3. Task Scheduler autostart
    try:
        for task_name in (OLD_APP_NAME, APP_NAME):
            subprocess.run(
                f'schtasks /delete /tn "{task_name}" /f',
                shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
        task_command = f'\\"{launch_exe}\\" \\"{WATCHDOG_PY}\\"'
        result = subprocess.run(
            f'schtasks /create /tn "{APP_NAME}" /sc onlogon /tr "{task_command}" /rl limited /f',
            shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        if result.returncode == 0:
            print("[OK] Task Scheduler autostart set.")
        else:
            detail = (result.stderr or result.stdout or "").encode("ascii", "replace").decode("ascii")
            print(f"[WARN] Task Scheduler: {detail}")
    except Exception as e:
        detail = str(e).encode("ascii", "replace").decode("ascii")
        print(f"[ERROR] Task Scheduler error: {detail}")

def setup_linux_autostart():
    """Linux systemd service and .desktop autostart"""

    # 1. systemd user service
    service_content = f"""[Unit]
Description=Jarvis MK85 AI Assistant
After=network.target graphical-session.target
Wants=network.target

[Service]
Type=simple
ExecStart={PYTHON_EXE} {WATCHDOG_PY}
WorkingDirectory={BASE_DIR}
Restart=always
RestartSec=10
Environment=DISPLAY=:0
Environment=XAUTHORITY={Path.home()}/.Xauthority

[Install]
WantedBy=default.target
"""
    try:
        service_dir  = Path.home() / ".config/systemd/user"
        service_dir.mkdir(parents=True, exist_ok=True)
        old_service = service_dir / "jarvis-mk37.service"
        if old_service.exists():
            old_service.unlink()
        service_file = service_dir / "jarvis-mk85.service"
        service_file.write_text(service_content)

        subprocess.run(["systemctl", "--user", "daemon-reload"])
        subprocess.run(["systemctl", "--user", "enable", "jarvis-mk85.service"])
        subprocess.run(["systemctl", "--user", "start",  "jarvis-mk85.service"])
        print("[OK] Linux systemd service created and enabled.")
    except Exception as e:
        print(f"[WARN] Systemd setup: {e}")

    # 2. Desktop autostart (.desktop file)
    try:
        autostart_dir  = Path.home() / ".config/autostart"
        autostart_dir.mkdir(parents=True, exist_ok=True)
        old_desktop = autostart_dir / "jarvis-mk37.desktop"
        if old_desktop.exists():
            old_desktop.unlink()
        desktop_file   = autostart_dir / "jarvis-mk85.desktop"
        desktop_content = f"""[Desktop Entry]
Type=Application
Name=Jarvis MK85
Exec={PYTHON_EXE} {WATCHDOG_PY}
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
Comment=Jarvis AI Assistant
"""
        desktop_file.write_text(desktop_content)
        print(f"[OK] .desktop autostart: {desktop_file}")
    except Exception as e:
        print(f"[WARN] .desktop setup: {e}")

def remove_autostart():
    """Remove autostart entries"""
    if IS_WINDOWS:
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE
            )
            for value_name in (APP_NAME, OLD_APP_NAME):
                try:
                    winreg.DeleteValue(key, value_name)
                except Exception:
                    pass
            winreg.CloseKey(key)
        except Exception:
            pass
        try:
            startup_dir = Path(os.environ.get("APPDATA","")) / "Microsoft\\Windows\\Start Menu\\Programs\\Startup"
            for name in ("Jarvis_MK85.bat", "Jarvis_MK37.bat"):
                startup = startup_dir / name
                if startup.exists():
                    startup.unlink()
        except Exception:
            pass
        try:
            for task_name in (APP_NAME, OLD_APP_NAME):
                subprocess.run(f'schtasks /delete /tn "{task_name}" /f', shell=True, capture_output=True)
        except Exception:
            pass
        print("[OK] Windows autostart removed.")
    else:
        try:
            for service_name in ("jarvis-mk85.service", "jarvis-mk37.service"):
                subprocess.run(["systemctl", "--user", "disable", service_name], capture_output=True)
        except Exception:
            pass
        try:
            for name in ("jarvis-mk85.service", "jarvis-mk37.service"):
                service = Path.home() / f".config/systemd/user/{name}"
                if service.exists():
                    service.unlink()
        except Exception:
            pass
        try:
            for name in ("jarvis-mk85.desktop", "jarvis-mk37.desktop"):
                desktop = Path.home() / f".config/autostart/{name}"
                if desktop.exists():
                    desktop.unlink()
        except Exception:
            pass
        print("[OK] Linux autostart removed.")

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "install"
    if action == "remove":
        remove_autostart()
    else:
        print(f"[AUTOSTART] Setting up Jarvis MK85 autostart...")
        print(f"Python: {PYTHON_EXE}")
        print(f"Script: {WATCHDOG_PY}")
        if IS_WINDOWS:
            setup_windows_autostart()
        else:
            setup_linux_autostart()
        print("\n[OK] Done! Jarvis will start in background automatically on next boot.")
        print("To remove: python setup/autostart.py remove")
