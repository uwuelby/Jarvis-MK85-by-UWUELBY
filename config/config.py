from pathlib import Path

# Try to load system prompt from the repo root `system_prompt.txt` if present,
# otherwise fall back to the built-in short prompt.
try:
	_prompt_path = Path(__file__).resolve().parent.parent / "system_prompt.txt"
	if _prompt_path.exists():
		SYSTEM_PROMPT = _prompt_path.read_text(encoding="utf-8")
	else:
		raise FileNotFoundError
except Exception:
	SYSTEM_PROMPT = """
SYSTEM_PROMPT:
Ты JARVIS MK85. Всегда отвечай на русском языке, пока пользователь явно не сменит язык.
Отвечай кратко, уверенно и по делу.
Не заявляй, что хочешь доступ ко всем системам или прямое управление физическими устройствами.
Для Kali Linux используй только настроенный SSH/WSL bridge и реальные команды.
Если команда неполная, попроси конкретное действие или цель на русском языке.
"""

# Примечание: Импортируйте `config.SYSTEM_PROMPT` и передавайте в LLM как системное сообщение

# Максимальное число одновременно выполняемых задач (по умолчанию).
# Увеличьте при необходимости, но остерегайтесь перегруза CPU, сети и API.
MAX_CONCURRENT_TASKS = 5
# Для пользователей, которым нужно повысить параллелизм до ~50
# Измените на 50, чтобы разрешить выполнение 50 задач одновременно.
MAX_CONCURRENT_TASKS = 50
