import os
import platform
import shutil
import subprocess
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]


def _try_import_psutil():
    try:
        import psutil
        return psutil
    except Exception:
        return None


def _run_short(command: list[str], timeout: int = 5) -> str:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        output = (result.stdout or result.stderr or "").strip()
        return output[:500]
    except Exception:
        return ""


def _gpu_status() -> str:
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        output = _run_short([
            nvidia_smi,
            "--query-gpu=name,memory.total,utilization.gpu",
            "--format=csv,noheader",
        ])
        if output:
            return f"NVIDIA GPU обнаружен: {output}"
        return "NVIDIA GPU обнаружен, но статус получить не удалось."

    cuda_home = os.environ.get("CUDA_PATH") or os.environ.get("CUDA_HOME")
    if cuda_home:
        return f"CUDA окружение найдено: {cuda_home}"

    return "Выделенная NVIDIA/CUDA GPU не обнаружена через nvidia-smi."


def _distributed_status() -> str:
    peers_file = BASE_DIR / "distributed" / "peers.json"
    env_peers = os.environ.get("JARVIS_COMPUTE_PEERS", "").strip()
    if env_peers:
        peers = [p.strip() for p in env_peers.split(",") if p.strip()]
        return f"Внешние compute peers из окружения: {len(peers)} ({', '.join(peers[:4])})."
    if peers_file.exists():
        try:
            text = peers_file.read_text(encoding="utf-8").strip()
            return f"Файл distributed peers найден: {peers_file.relative_to(BASE_DIR)} ({len(text)} символов)."
        except Exception:
            return "Файл distributed peers найден, но прочитать его не удалось."
    return "Распределенные compute peers пока не настроены."


def _runtime_status() -> dict:
    psutil = _try_import_psutil()
    cpu_count = os.cpu_count() or 1
    info = {
        "os": f"{platform.system()} {platform.release()}",
        "cpu_count": cpu_count,
        "recommended_workers": max(1, min(cpu_count, 8)),
        "ram": "неизвестно",
        "ram_percent": None,
        "disk": "неизвестно",
    }
    if psutil:
        try:
            mem = psutil.virtual_memory()
            info["ram_percent"] = mem.percent
            info["ram"] = f"{mem.available // 1024 // 1024} МБ свободно из {mem.total // 1024 // 1024} МБ"
        except Exception:
            pass
        try:
            disk = psutil.disk_usage(str(BASE_DIR.anchor or "/"))
            info["disk"] = f"{disk.free // 1024 // 1024 // 1024} ГБ свободно"
        except Exception:
            pass
    return info


def _format_status() -> str:
    runtime = _runtime_status()
    python_path = shutil.which("python") or "не найден"
    wsl_state = "доступен" if shutil.which("wsl") else "не найден"
    cloud_keys = [
        key for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY")
        if os.environ.get(key)
    ]

    lines = [
        "Вычислительное ядро Жарвиса активно.",
        f"ОС: {runtime['os']}",
        f"CPU-потоки: {runtime['cpu_count']} | рекомендуемые workers: {runtime['recommended_workers']}",
        f"RAM: {runtime['ram']}",
        f"Диск: {runtime['disk']}",
        f"Python: {python_path}",
        f"WSL: {wsl_state}",
        _gpu_status(),
        _distributed_status(),
        f"Cloud/API ключи в окружении: {', '.join(cloud_keys) if cloud_keys else 'не обнаружены'}",
    ]
    return "\n".join(lines)


def _format_plan(task: str) -> str:
    runtime = _runtime_status()
    task = task or "тяжелая аналитическая задача"
    workers = runtime["recommended_workers"]
    return (
        f"План усиления вычислений для задачи: {task}\n"
        f"1. Локально: разбить работу на пакеты и запускать до {workers} workers параллельно.\n"
        "2. Память: держать batch-обработку, не загружать весь датасет в RAM сразу.\n"
        "3. GPU: если доступен nvidia-smi/CUDA, переносить матрицы, ML и обработку аудио/видео на GPU.\n"
        "4. WSL/Kali: тяжелые Linux/security операции отправлять в WSL/Kali, когда связь настроена.\n"
        "5. Распределение: добавить trusted peers через JARVIS_COMPUTE_PEERS для безопасного dispatch.\n"
        "6. Cloud: при наличии API-ключей использовать облачные модели только для разрешенных задач и без секретных данных."
    )


def _format_optimize() -> str:
    runtime = _runtime_status()
    warnings = []
    ram_percent = runtime.get("ram_percent")
    if isinstance(ram_percent, (int, float)) and ram_percent > 85:
        warnings.append("RAM загружена выше 85%: уменьшите batch size или закройте тяжелые процессы.")
    if runtime["cpu_count"] <= 2:
        warnings.append("Мало CPU-потоков: лучше использовать облачный/распределенный режим для тяжелых задач.")
    if "не обнаружена" in _gpu_status():
        warnings.append("GPU-ускорение не найдено: ML/видео задачи будут идти через CPU.")

    lines = [
        "Режим оптимизации вычислений:",
        f"- Workers: {runtime['recommended_workers']}",
        "- Очередь задач: включать для долгих операций, чтобы GUI не зависал.",
        "- Кэширование: сохранять промежуточные результаты больших анализов.",
        "- Приоритет: интерактивные команды выше фоновых сканов.",
    ]
    if warnings:
        lines.append("Предупреждения:")
        lines.extend(f"- {warning}" for warning in warnings)
    else:
        lines.append("Критичных ограничений не обнаружено.")
    return "\n".join(lines)


def compute_core_action(parameters: dict | None = None) -> str:
    parameters = parameters or {}
    action = str(parameters.get("action", "status")).strip().lower()
    task = str(parameters.get("task", "")).strip()

    if action in {"status", "audit", "health"}:
        return _format_status()
    if action in {"plan", "scale_plan"}:
        return _format_plan(task)
    if action in {"optimize", "turbo", "boost"}:
        return _format_optimize()
    if action in {"gpu", "gpu_status"}:
        return _gpu_status()
    if action in {"distributed", "peers"}:
        return _distributed_status()

    return "Неизвестное действие compute_core. Используйте status, plan, optimize, gpu или distributed."
