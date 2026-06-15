"""
Lightweight adaptive recommender.
Scans short-term memory for repeated patterns and suggests helpful actions.
"""
from typing import Optional
from memory.memory_layers import get_short_term
import re


def _count_keyword_occurrences(keyword: str, recent: list[dict]) -> int:
    cnt = 0
    for item in recent:
        t = item.get("text", "")
        if keyword in t.lower():
            cnt += 1
    return cnt


def check_for_recommendation() -> Optional[str]:
    recent = get_short_term()
    if not recent:
        return None

    # Example rule: if user runs 'nmap' frequently, suggest scheduling or helper
    nmap_count = _count_keyword_occurrences("nmap", recent[-40:])
    if nmap_count >= 3:
        return (
            "Я заметил, что вы несколько раз запускали nmap. Могу автоматизировать регулярные сканы и делать отчет каждый день в 09:00."
        )

    # If many 'tired' mentions, suggest a break
    tired_count = sum(1 for item in recent if item.get("intent") == "none" and "tired" in item.get("text", "").lower())
    if tired_count >= 2:
        return "Похоже, вы устали. Рекомендую 20-минутный перерыв для концентрации. Могу поставить напоминание."

    return None
