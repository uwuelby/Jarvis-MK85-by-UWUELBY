"""Jarvis-style user-facing lines (Uzbek Latin, owner = "Ser")."""
from __future__ import annotations

from .events import Event, Severity

OWNER = "Ser"
_QUESTION = "Bajaraymi? (tasdiq talab qilinadi)"


def voice(event: Event) -> str:
    body = (event.title or event.message or event.kind).strip()
    if event.severity >= Severity.CRITICAL:
        # F.R.I.D.A.Y. mode: terse, no pleasantries
        words = f"{body}. {OWNER}.".split()
        line = " ".join(words[:12])
    elif event.severity == Severity.WARN:
        extra = f" {event.message.strip()}" if event.message and event.message.strip() != body else ""
        line = f"{OWNER}, diqqat: {body}.{extra}"
    else:
        if event.kind.startswith("wellbeing.break"):
            line = f"{OWNER}, {body.lower()}. Ekran qochmaydi, qahva esa sovib qoladi."
        else:
            line = f"{OWNER}, ma'lumot uchun: {body}."
    if event.proposed_action:
        label = event.proposed_action.get("label")
        line += f" {label}? " if label and event.severity < Severity.CRITICAL else " "
        line += _QUESTION
    return " ".join(line.split())
