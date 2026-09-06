import re
from typing import Any

INTENT_PATTERNS = {
    "shutdown": [
        r"\b(shutdown|power off|poweroff|o'chir|o‘chir|выключи|выключить|выключение)\b",
        r"\b(shut down|power down|turn off|turn the system off)\b",
    ],
    "sleep": [
        r"\b(sleep mode|sleep|pause|uyqu|dam ol|dam olish|установи режим сна|спать)\b",
    ],
    "reminder": [
        r"\b(remind|reminder|eslatma|eslat|напомни|напомнить|напоминание)\b",
    ],
    "query": [
        r"\b(what|who|where|when|how|qanday|kim|qayerda|qachon|nima)\b",
    ],
    "kali": [
        r"\b(kali|penetration|pentest|skaner|skanerlash|nmap|hydra|sqlmap)\b",
    ],
}

REFERENCE_WORDS = [
    "uni", "u", "o'sha", "o‘sha", "buni", "shuni", "o'zi", "o‘zi", "bu", "that", "this",
    "he", "she", "it", "they", "him", "her",
]

EXPLICIT_KWORK_PATTERNS = [
    "[kwork_task]",
    "kwork.ru",
    "/kwork",
    " kwork ",
    "кворк",
    "кворк.ру",
    "создай отклик",
    "создать отклик",
    "create proposal",
    "create freelance proposal",
    "proposal task",
    "freelance task",
    "commercial task",
    "job task",
    "отклик на заказ",
    "на бирже",
    "на фрилансе",
    "work order",
]


def has_explicit_kwork_trigger(text: str) -> bool:
    """Kwork/proposal parsing must require an explicit trigger only."""
    lower = (text or "").strip().lower()
    if not lower:
        return False
    if any(marker in lower for marker in EXPLICIT_KWORK_PATTERNS):
        return True
    match = re.search(r"^(?:/)?(?:kwork|кворк)\b", lower)
    if match:
        return True
    match = re.search(r"^(?:сделай|создай|создать|напиши)\s+(?:отклик|proposal|проект|заказ)\b", lower)
    return bool(match)


def detect_intent(text: str, context: list[dict] | None = None) -> dict[str, Any]:
    """A strict intent classifier.

    Rules (in priority order):
    1. Kwork/proposal intent only when an explicit trigger is present (e.g. 'kwork.ru' or '[KWORK_TASK]').
    2. System intent when system-related keywords are present (audit, vault, безопасность, main.py, код, диагностика, Сэр, Jarvis, etc.).
    3. Fall back to the existing pattern-based intents defined in INTENT_PATTERNS.
    4. If the text is a reference to a previous user turn, return 'reference'.
    5. Otherwise return 'none'.
    """
    lower = text.lower().strip()
    if not lower:
        return {"intent": "none", "entities": {}, "confidence": 0.0}

    # Explicit Kwork / commercial task triggers (must be explicit)
    if has_explicit_kwork_trigger(lower):
        return {"intent": "kwork", "entities": {}, "confidence": 0.95}

    # System keywords that should route to the Central Brain by default
    SYSTEM_KEYWORDS = [
        "аудит",
        "инспекция",
        "vault",
        "безопасность",
        "main.py",
        "код",
        "диагностика",
        "сэр",
        "sir",
        "jarvis",
        "джарвис",
    ]
    if any(kw in lower for kw in SYSTEM_KEYWORDS):
        return {"intent": "system", "entities": {}, "confidence": 0.95}

    # Fallback to existing pattern-based intents
    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, lower):
                return {
                    "intent": intent,
                    "entities": {},
                    "confidence": 0.85,
                }

    # Reference resolution using context (unchanged behavior)
    if context:
        previous_user = next(
            (
                turn.get("text")
                for turn in reversed(context)
                if isinstance(turn, dict)
                and turn.get("role") == "user"
                and isinstance(turn.get("text"), str)
                and turn.get("text").strip()
            ),
            None,
        )
        if previous_user and any(word in lower for word in REFERENCE_WORDS):
            return {
                "intent": "reference",
                "entities": {"resolved_text": previous_user},
                "confidence": 0.72,
            }

    return {"intent": "none", "entities": {}, "confidence": 0.0}


def resolve_reference(text: str, context: list[dict] | None = None) -> str:
    if not context:
        return text

    lower = text.lower()
    if any(word in lower for word in REFERENCE_WORDS):
        previous_user = None
        for turn in reversed(context):
            if not isinstance(turn, dict):
                continue
            role = turn.get("role")
            turn_text = turn.get("text", "")
            if role == "user" and isinstance(turn_text, str) and turn_text.strip():
                previous_user = turn_text
                break
        if previous_user:
            return f"{text} (reference resolved to: {previous_user})"
    return text
