"""Local REST bridge for controlled Jarvis execution.

Start:
    python api_bridge.py

The bridge binds to localhost by default. Set JARVIS_BRIDGE_TOKEN to require
an ``X-Bridge-Token`` header on every request.
"""

from __future__ import annotations

import asyncio
import logging
import os
import platform
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import psutil
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "execution.log"
HOST = os.getenv("JARVIS_BRIDGE_HOST", "127.0.0.1")
PORT = int(os.getenv("JARVIS_BRIDGE_PORT", "8000"))
BRIDGE_TOKEN = os.getenv("JARVIS_BRIDGE_TOKEN", "").strip()
MAX_SCRIPT_SIZE = 100_000
MAX_COMMAND_SIZE = 4_000
DEFAULT_TIMEOUT = 30
MAX_TIMEOUT = 300

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("jarvis.api_bridge")

app = FastAPI(title="Jarvis Local API Bridge", version="1.0.0")
jobs: dict[str, asyncio.Task[None]] = {}


class ScriptRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_SCRIPT_SIZE)
    timeout: int = Field(default=DEFAULT_TIMEOUT, ge=1, le=MAX_TIMEOUT)


class CommandRequest(BaseModel):
    command: str = Field(min_length=1, max_length=MAX_COMMAND_SIZE)
    shell: Literal["powershell", "linux"] | None = None
    timeout: int = Field(default=DEFAULT_TIMEOUT, ge=1, le=MAX_TIMEOUT)


def _require_token(x_bridge_token: str | None = Header(default=None)) -> None:
    if BRIDGE_TOKEN and x_bridge_token != BRIDGE_TOKEN:
        raise HTTPException(status_code=401, detail={"status": "error", "message": "Invalid bridge token"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _shell_command(request: CommandRequest) -> list[str]:
    selected = request.shell or ("powershell" if os.name == "nt" else "linux")
    if selected == "powershell":
        if os.name != "nt":
            raise ValueError("PowerShell execution is only available on Windows")
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", request.command]
    return ["/bin/sh", "-lc", request.command]


def _run_process(command: list[str], timeout: int) -> dict[str, object]:
    try:
        result = subprocess.run(
            command,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return {
            "status": "ok" if result.returncode == 0 else "error",
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "status": "error",
            "message": f"Execution timed out after {timeout} seconds",
            "stdout": (exc.stdout or ""),
            "stderr": (exc.stderr or ""),
        }
    except OSError as exc:
        return {"status": "error", "message": f"Process launch failed: {exc}"}


async def _run_script_job(job_id: str, code: str, timeout: int, path: Path) -> None:
    try:
        path.write_text(code, encoding="utf-8")
        result = await asyncio.to_thread(
            _run_process,
            [sys.executable, str(path)],
            timeout,
        )
        logger.info("script job=%s result=%s", job_id, result.get("status"))
    except OSError:
        logger.exception("script job=%s failed", job_id)
    finally:
        path.unlink(missing_ok=True)
        jobs.pop(job_id, None)


@app.get("/health", dependencies=[Depends(_require_token)])
async def health() -> dict[str, object]:
    try:
        network = psutil.net_io_counters()
        return {
            "status": "ok",
            "timestamp": _now(),
            "system": platform.platform(),
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
            "network": {
                "bytes_sent": network.bytes_sent,
                "bytes_received": network.bytes_recv,
            },
        }
    except (OSError, RuntimeError) as exc:
        logger.exception("health check failed")
        return {"status": "error", "message": str(exc)}


@app.post("/execute/script", status_code=202, dependencies=[Depends(_require_token)])
async def execute_script(request: ScriptRequest) -> dict[str, object]:
    job_id = uuid.uuid4().hex
    path = Path(tempfile.gettempdir()) / f"jarvis_bridge_{job_id}.py"
    task = asyncio.create_task(_run_script_job(job_id, request.code, request.timeout, path))
    jobs[job_id] = task
    logger.info("accepted script job=%s", job_id)
    return {"status": "accepted", "job_id": job_id, "message": "Script started in background"}


@app.post("/execute/command", dependencies=[Depends(_require_token)])
async def execute_command(request: CommandRequest) -> dict[str, object]:
    try:
        command = _shell_command(request)
    except ValueError as exc:
        logger.warning("command rejected: %s", exc)
        return {"status": "error", "message": str(exc)}
    logger.info("executing %s command", request.shell or platform.system())
    return await asyncio.to_thread(_run_process, command, request.timeout)


if __name__ == "__main__":
    logger.info("Starting Jarvis API bridge on http://%s:%s", HOST, PORT)
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
