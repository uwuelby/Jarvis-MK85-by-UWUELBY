"""
Simple supervisor/watchdog for Jarvis main.py.

Behavior:
- Starts main.py as a subprocess
- Polls the readiness endpoint (http://127.0.0.1:9000/health/ready) every CHECK_INTERVAL
- If readiness check fails for MAX_CONSECUTIVE_FAILURES, attempts to gracefully terminate child and restart with exponential backoff
- Limits restart storms with MAX_RESTARTS_PER_WINDOW

Run:
    python tools/watchdog.py

Note: This is a pragmatic supervisor for local installations. For production, run under a proper service manager (systemd, nssm).
"""
from __future__ import annotations

import subprocess
import time
import requests
import sys
import os
from datetime import datetime, timedelta

MAIN_CMD = [sys.executable, os.path.join(os.path.dirname(__file__), '..', 'main.py')]
HEALTH_URL = "http://127.0.0.1:9000/health/ready"
CHECK_INTERVAL = 5.0
MAX_CONSECUTIVE_FAILURES = 3
MAX_RESTARTS_PER_WINDOW = 5
RESTART_WINDOW_SECONDS = 300  # 5 minutes
INITIAL_BACKOFF = 1.0
MAX_BACKOFF = 60.0


def start_child():
    print(f"[watchdog] Starting child: {' '.join(MAIN_CMD)}")
    return subprocess.Popen(MAIN_CMD, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def poll_ready(timeout=2.0) -> bool:
    try:
        r = requests.get(HEALTH_URL, timeout=timeout)
        if r.status_code == 200:
            data = r.json()
            return bool(data.get("ready", False))
    except Exception:
        return False
    return False


def tail_output(proc):
    # Non-blocking tail of child stdout: print lines as they appear
    try:
        if proc.stdout:
            for line in proc.stdout.readline, :
                break
    except Exception:
        pass


def main():
    restarts = []
    backoff = INITIAL_BACKOFF
    child = start_child()

    consecutive_failures = 0
    try:
        while True:
            # Poll readiness
            ready = poll_ready(timeout=1.0)
            if ready:
                consecutive_failures = 0
                backoff = INITIAL_BACKOFF
            else:
                consecutive_failures += 1
                print(f"[watchdog] readiness poll failed ({consecutive_failures})")

            # If too many failures, restart child
            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                now = datetime.utcnow()
                # prune restarts window
                restarts = [t for t in restarts if (now - t).total_seconds() < RESTART_WINDOW_SECONDS]
                if len(restarts) >= MAX_RESTARTS_PER_WINDOW:
                    print("[watchdog] Too many restarts in window, backing off and alerting. Sleeping longer.")
                    time.sleep(MAX_BACKOFF)
                    continue

                print("[watchdog] Attempting to restart child process due to readiness failures")
                # attempt graceful terminate
                try:
                    child.terminate()
                    child.wait(timeout=10)
                except Exception:
                    try:
                        child.kill()
                    except Exception:
                        pass
                restarts.append(now)
                print(f"[watchdog] Restarting in {backoff:.1f}s (backoff)")
                time.sleep(backoff)
                backoff = min(backoff * 2, MAX_BACKOFF)
                child = start_child()
                consecutive_failures = 0

            # Print a short heartbeat
            print(f"[watchdog] child pid={child.pid}, ready={ready}, failures={consecutive_failures}")
            # sleep before next check
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        print("[watchdog] KeyboardInterrupt, shutting down child and exiting")
        try:
            child.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
