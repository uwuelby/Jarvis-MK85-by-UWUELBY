import os
import sys
from dataclasses import dataclass


PROTECTED_NAMES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "dwm.exe",
    "explorer.exe",
    "python.exe",
    "pythonw.exe",
}

HIDDEN_FROM_TOP = {
    "system idle process",
}

PRIORITY_LABELS = {
    "low": "низкий",
    "below_normal": "ниже обычного",
    "normal": "обычный",
    "above_normal": "выше обычного",
    "high": "высокий",
}


@dataclass
class ProcessRow:
    pid: int
    name: str
    cpu: float
    memory: float
    status: str


def _psutil():
    try:
        import psutil
        return psutil
    except Exception as exc:
        raise RuntimeError("Для управления процессами нужен psutil.") from exc


def _is_protected(name: str, pid: int | None = None) -> bool:
    if pid == os.getpid():
        return True
    return (name or "").lower() in PROTECTED_NAMES


def _collect_processes(filter_text: str = "", limit: int = 20) -> list[ProcessRow]:
    psutil = _psutil()
    rows: list[ProcessRow] = []
    filter_text = (filter_text or "").lower().strip()

    # First call primes CPU counters.
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            proc.cpu_percent(None)
        except Exception:
            pass

    for proc in psutil.process_iter(["pid", "name", "memory_percent", "status"]):
        try:
            info = proc.info
            name = info.get("name") or "unknown"
            if name.lower() in HIDDEN_FROM_TOP:
                continue
            if filter_text and filter_text not in name.lower():
                continue
            rows.append(ProcessRow(
                pid=int(info.get("pid") or 0),
                name=name,
                cpu=float(proc.cpu_percent(interval=0.0)),
                memory=float(info.get("memory_percent") or 0.0),
                status=str(info.get("status") or "unknown"),
            ))
        except Exception:
            continue

    rows.sort(key=lambda row: (row.cpu, row.memory), reverse=True)
    return rows[:max(1, min(limit, 50))]


def _format_rows(rows: list[ProcessRow], title: str = "Процессы") -> str:
    if not rows:
        return f"{title}: ничего не найдено."
    lines = [title]
    for row in rows:
        protected = " [защищен]" if _is_protected(row.name, row.pid) else ""
        lines.append(
            f"{row.pid:6} | {row.name[:28]:28} | CPU:{row.cpu:5.1f}% | RAM:{row.memory:4.1f}% | {row.status}{protected}"
        )
    return "\n".join(lines)


def _profile(limit: int = 12) -> str:
    psutil = _psutil()
    cpu = psutil.cpu_percent(interval=0.4)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    rows = _collect_processes(limit=limit)

    lines = [
        "Профиль производительности:",
        f"CPU: {cpu:.0f}% | RAM: {mem.percent:.0f}% | Диск: {disk.percent:.0f}%",
        _format_rows(rows, "Самые тяжелые процессы"),
    ]
    return "\n".join(lines)


def _optimize_plan(limit: int = 10) -> str:
    rows = _collect_processes(limit=limit)
    candidates = [row for row in rows if not _is_protected(row.name, row.pid)]
    heavy = [row for row in candidates if row.cpu >= 10 or row.memory >= 5]

    lines = ["План оптимизации процессов:"]
    if heavy:
        lines.append("Кандидаты для проверки:")
        for row in heavy[:8]:
            lines.append(f"- PID {row.pid}: {row.name} CPU {row.cpu:.1f}% RAM {row.memory:.1f}%")
    else:
        lines.append("Явных тяжелых пользовательских процессов не найдено.")
    lines.extend([
        "Безопасные действия:",
        "- Понизить приоритет фоновых приложений.",
        "- Закрывать только явно выбранные PID/имена.",
        "- Не трогать системные процессы, Explorer, Python/Jarvis и службы Windows.",
    ])
    return "\n".join(lines)


def _find(name: str) -> str:
    if not name:
        return "Укажите имя процесса для поиска."
    rows = _collect_processes(filter_text=name, limit=30)
    return _format_rows(rows, f"Найдено по запросу '{name}'")


def _get_target_processes(pid=None, name: str = ""):
    psutil = _psutil()
    if pid:
        proc = psutil.Process(int(pid))
        return [proc]
    if not name:
        return []
    matches = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            proc_name = proc.info.get("name") or ""
            if name.lower() in proc_name.lower():
                matches.append(proc)
        except Exception:
            pass
    return matches


def _priority_value(psutil, level: str):
    level = (level or "normal").lower().strip()
    if sys.platform == "win32":
        return {
            "low": psutil.IDLE_PRIORITY_CLASS,
            "below_normal": psutil.BELOW_NORMAL_PRIORITY_CLASS,
            "normal": psutil.NORMAL_PRIORITY_CLASS,
            "above_normal": psutil.ABOVE_NORMAL_PRIORITY_CLASS,
            "high": psutil.HIGH_PRIORITY_CLASS,
        }.get(level, psutil.NORMAL_PRIORITY_CLASS)
    return {
        "low": 10,
        "below_normal": 5,
        "normal": 0,
        "above_normal": -5,
        "high": -10,
    }.get(level, 0)


def _set_priority(pid=None, name: str = "", level: str = "normal") -> str:
    psutil = _psutil()
    targets = _get_target_processes(pid=pid, name=name)
    if not targets:
        return "Процесс для изменения приоритета не найден."

    changed = []
    skipped = []
    priority = _priority_value(psutil, level)
    for proc in targets[:10]:
        try:
            proc_name = proc.name()
            if _is_protected(proc_name, proc.pid):
                skipped.append(f"{proc.pid}:{proc_name}")
                continue
            proc.nice(priority)
            changed.append(f"{proc.pid}:{proc_name}")
        except Exception as exc:
            skipped.append(f"{getattr(proc, 'pid', '?')}:{exc}")
    label = PRIORITY_LABELS.get(level, level)
    return f"Приоритет '{label}' применен: {', '.join(changed) or 'нет'}." + (f" Пропущено: {', '.join(skipped)}." if skipped else "")


def _suspend_resume(action: str, pid=None, name: str = "") -> str:
    targets = _get_target_processes(pid=pid, name=name)
    if not targets:
        return "Процесс не найден."
    done = []
    skipped = []
    for proc in targets[:10]:
        try:
            proc_name = proc.name()
            if _is_protected(proc_name, proc.pid):
                skipped.append(f"{proc.pid}:{proc_name}")
                continue
            if action == "suspend":
                proc.suspend()
            else:
                proc.resume()
            done.append(f"{proc.pid}:{proc_name}")
        except Exception as exc:
            skipped.append(f"{getattr(proc, 'pid', '?')}:{exc}")
    verb = "приостановлены" if action == "suspend" else "возобновлены"
    return f"Процессы {verb}: {', '.join(done) or 'нет'}." + (f" Пропущено: {', '.join(skipped)}." if skipped else "")


def _kill(pid=None, name: str = "") -> str:
    targets = _get_target_processes(pid=pid, name=name)
    if not targets:
        return "Процесс для завершения не найден."
    killed = []
    skipped = []
    for proc in targets[:10]:
        try:
            proc_name = proc.name()
            if _is_protected(proc_name, proc.pid):
                skipped.append(f"{proc.pid}:{proc_name}")
                continue
            proc.terminate()
            killed.append(f"{proc.pid}:{proc_name}")
        except Exception as exc:
            skipped.append(f"{getattr(proc, 'pid', '?')}:{exc}")
    return f"Завершены процессы: {', '.join(killed) or 'нет'}." + (f" Пропущено: {', '.join(skipped)}." if skipped else "")


def process_optimizer_action(parameters: dict | None = None) -> str:
    parameters = parameters or {}
    action = str(parameters.get("action", "profile")).lower().strip()
    name = str(parameters.get("name", "") or parameters.get("filter", "")).strip()
    pid = parameters.get("pid")
    limit = int(parameters.get("limit", 15) or 15)
    level = str(parameters.get("priority", parameters.get("level", "normal"))).strip().lower()

    if action in {"profile", "monitor", "status"}:
        return _profile(limit=limit)
    if action in {"list", "top"}:
        return _format_rows(_collect_processes(filter_text=name, limit=limit), "Процессы")
    if action == "find":
        return _find(name)
    if action in {"optimize", "recommend", "plan"}:
        return _optimize_plan(limit=limit)
    if action in {"set_priority", "priority", "nice"}:
        return _set_priority(pid=pid, name=name, level=level)
    if action in {"suspend", "resume"}:
        return _suspend_resume(action=action, pid=pid, name=name)
    if action in {"kill", "terminate"}:
        return _kill(pid=pid, name=name)

    return "Неизвестное действие process_optimizer. Используйте profile, list, find, optimize, set_priority, suspend, resume или kill."
