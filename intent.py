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


def detect_intent(text: str, context: list[dict] | None = None) -> dict[str, Any]:
    lower = text.lower().strip()
    if not lower:
        return {"intent": "none", "entities": {}, "confidence": 0.0}

    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, lower):
                return {
                    "intent": intent,
                    "entities": {},
                    "confidence": 0.85,
                }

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
