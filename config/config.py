from pathlib import Path

# Prefer the new JARVIS persona prompt in runtime/central_brain when present.
try:
    from runtime.central_brain.jarvis_system_prompt import get_jarvis_system_prompt
    SYSTEM_PROMPT = get_jarvis_system_prompt()
except Exception:
    try:
        _prompt_path = Path(__file__).resolve().parent.parent / "system_prompt.txt"
        if _prompt_path.exists():
            SYSTEM_PROMPT = _prompt_path.read_text(encoding="utf-8")
        else:
            raise FileNotFoundError
    except Exception:
        SYSTEM_PROMPT = """
SYSTEM_PROMPT:
You are JARVIS, the central intelligence for Sir.
Address the user as Sir.
Be brief, elegant, confident, and technically precise.
Do not use generic tech support phrasing, long preambles, or empty pleasantries.
If the request is risky or incomplete, ask for the missing fact and propose a safe next step.
"""

# Примечание: Импортируйте `config.SYSTEM_PROMPT` и передавайте в LLM как системное сообщение

# Максимальное число одновременно выполняемых задач (по умолчанию).
# Увеличьте при необходимости, но остерегайтесь перегруза CPU, сети и API.
MAX_CONCURRENT_TASKS = 5
# Для пользователей, которым нужно повысить параллелизм до ~50
# Измените на 50, чтобы разрешить выполнение 50 задач одновременно.
MAX_CONCURRENT_TASKS = 50
