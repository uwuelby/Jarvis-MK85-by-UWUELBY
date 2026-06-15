import subprocess
import sys
import time
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
MAIN_PY = BASE_DIR / "main.py"
PYTHON_EXE = Path(sys.executable)
PYTHONW_EXE = PYTHON_EXE.with_name("pythonw.exe") if sys.platform == "win32" else PYTHON_EXE
LAUNCH_EXE = PYTHONW_EXE if PYTHONW_EXE.exists() else PYTHON_EXE
CHECK_INTERVAL_SECONDS = 20


def _is_jarvis_running() -> bool:
    try:
        import psutil
    except Exception:
        return False

    current_pid = None
    try:
        current_pid = psutil.Process().pid
    except Exception:
        pass

    main_path = str(MAIN_PY).lower()
    for proc in psutil.process_iter(["pid", "cmdline"]):
        try:
            if current_pid and proc.info.get("pid") == current_pid:
                continue
            cmdline = " ".join(proc.info.get("cmdline") or []).lower()
            if main_path in cmdline and "--background" in cmdline:
                return True
        except Exception:
            continue
    return False


def _start_jarvis() -> None:
    subprocess.Popen(
        [str(LAUNCH_EXE), str(MAIN_PY), "--background"],
        cwd=str(BASE_DIR),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )


def main() -> None:
    while True:
        if not _is_jarvis_running():
            _start_jarvis()
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
