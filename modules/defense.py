import subprocess

SSH_USER = "kali"
SSH_HOST = "172.20.10.3"
DEFAULT_TIMEOUT = 180


def _run_remote(command: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    ssh_command = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=no",
        f"{SSH_USER}@{SSH_HOST}",
        "bash",
        "-lc",
        command,
    ]
    result = subprocess.run(
        ssh_command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    output = (result.stdout or result.stderr or "").strip()
    if result.returncode != 0:
        return f"Defense module remote response:\n{output}"
    return output or "Defense module completed without output."


def scan_system() -> str:
    command = "sudo lynis audit system --quick"
    response = _run_remote(command)
    if "command not found" in response.lower() or "not installed" in response.lower():
        return (
            "Defense module: на Kali не найден lynis. "
            "Попробуйте установить lynis или используйте другой защитный инструмент."
        )
    return response
