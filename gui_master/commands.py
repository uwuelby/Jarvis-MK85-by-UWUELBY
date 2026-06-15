import subprocess
import threading
import os
from pathlib import Path
from typing import List

ACTIVE_PROCESSES = []
PROCESS_LOCK = threading.Lock()

# Allowed Kali-like tool actions that may be launched locally if installed.
ALLOWED_ACTIONS = {'nmap', 'hydra', 'sqlmap', 'osint', 'block', 'exploit', 'stealth', 'builder'}

# Optional supported paths and defaults for local Kali tools.
DEFAULT_TARGET = '127.0.0.1'


def _track_process(proc: subprocess.Popen, label: str):
    with PROCESS_LOCK:
        ACTIVE_PROCESSES.append(proc)
    proc.wait()
    with PROCESS_LOCK:
        if proc in ACTIVE_PROCESSES:
            ACTIVE_PROCESSES.remove(proc)


def _run_subprocess(args: List[str], label: str):
    try:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except FileNotFoundError:
        return f"Tool {label} is not installed or not found in PATH."
    except Exception as exc:
        return f"Failed to start {label}: {exc}"

    thread = threading.Thread(target=_track_process, args=(proc, label), daemon=True)
    thread.start()
    return f"{label} started with PID {proc.pid}."


def run_nmap(target: str = DEFAULT_TARGET):
    args = ['nmap', '-sV', '--top-ports', '20', target]
    return _run_subprocess(args, 'nmap')


def run_hydra(target: str = DEFAULT_TARGET):
    wordlist = '/usr/share/wordlists/rockyou.txt'
    args = ['hydra', '-L', wordlist, '-P', wordlist, f'ssh://{target}']
    return _run_subprocess(args, 'hydra')


def run_sqlmap(target: str = DEFAULT_TARGET):
    args = ['sqlmap', '-u', f'http://{target}', '--batch', '--level', '1']
    return _run_subprocess(args, 'sqlmap')


def run_osint(target: str = DEFAULT_TARGET):
    args = ['sherlock', target]
    return _run_subprocess(args, 'osint')


def block_mode():
    with PROCESS_LOCK:
        procs = list(ACTIVE_PROCESSES)
    if not procs:
        return 'No active Kali processes to stop.'

    stopped = []
    for proc in procs:
        try:
            proc.terminate()
            proc.kill()
            stopped.append(str(proc.pid))
        except Exception:
            pass

    with PROCESS_LOCK:
        ACTIVE_PROCESSES.clear()

    if stopped:
        return f'Stopped active processes: {", ".join(stopped)}.'
    return 'Unable to stop active processes.'


def execute_action(name: str, simulate: bool = False):
    name = name.lower()
    if name not in ALLOWED_ACTIONS:
        return f"Action '{name}' is not recognized or not allowed."

    if name == 'block':
        return block_mode()
    if name == 'nmap':
        return run_nmap()
    if name == 'hydra':
        return run_hydra()
    if name == 'sqlmap':
        return run_sqlmap()
    if name == 'osint':
        return run_osint()
    if simulate:
        return f"[SIMULATION] {name} executed in safe mode."

    return f"'{name}' is a placeholder action. To run it install the corresponding Kali tool and retry."