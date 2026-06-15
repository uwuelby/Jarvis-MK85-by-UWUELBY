from PyQt6 import QtWidgets
import sys
import os
import subprocess
import threading
import time

try:
    from .interface import JarvisInterface
except ImportError:
    root = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    from gui_master.interface import JarvisInterface

KALI_SSH_USER = 'kali'
KALI_SSH_HOST = '172.20.10.3'
KALI_SSH_PORT = 22


def check_kali_ssh() -> bool:
    ssh_cmd = [
        'ssh',
        '-o', 'BatchMode=yes',
        '-o', 'ConnectTimeout=5',
        f'{KALI_SSH_USER}@{KALI_SSH_HOST}',
        'echo', 'ok'
    ]
    try:
        result = subprocess.run(ssh_cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        return result.returncode == 0 and 'ok' in result.stdout
    except FileNotFoundError:
        return False
    except Exception:
        return False


def _run_connection_check(window: JarvisInterface):
    window.set_connection_status('Kali SSH: checking...')
    success = check_kali_ssh()
    if success:
        window.set_connection_status('Kali SSH: connected')
        window.append_log('Kali SSH connection verified.')
    else:
        window.set_connection_status('Kali SSH: unreachable')
        window.append_log('Kali SSH check failed. Verify network and credentials.')


def main():
    app = QtWidgets.QApplication(sys.argv)
    win = JarvisInterface()
    win.show()

    threading.Thread(target=_run_connection_check, args=(win,), daemon=True).start()

    sys.exit(app.exec())

if __name__ == '__main__':
    main()
