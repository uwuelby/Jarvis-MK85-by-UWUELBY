"""Gate-checked remediation. Nothing runs unless the gate allows AND execute() is called."""
from __future__ import annotations

import logging
from typing import Any, Callable

from .events import Event

log = logging.getLogger(__name__)

Executor = Callable[[Event], str]


def _analyze_traceback(event: Event) -> str:
    return str(event.data.get("hint") or "Tahlil uchun ma'lumot yo'q.")


class ActionRouter:
    def __init__(self, gate: Any = None) -> None:
        self._gate = gate
        # Executors for process_kill / server_restart are intentionally NOT
        # registered by default; the owner wires them via register().
        self._executors: dict[str, Executor] = {"nervous:analyze_traceback": _analyze_traceback}

    def register(self, capability: str, fn: Executor) -> None:
        self._executors[capability] = fn

    def _get_gate(self) -> Any:
        if self._gate is None:
            from core.autonomy.gate import get_gate  # lazy: heavy import
            self._gate = get_gate()
        return self._gate

    def propose(self, event: Event) -> dict[str, Any]:
        action = event.proposed_action
        if not action:
            return {"allowed": False, "message": "Taklif qilingan amal yo'q."}
        try:
            block = self._get_gate().check_or_block(
                action["capability"], action.get("args") or {}, source="nervous")
        except Exception as exc:
            log.warning("gate check failed: %s", type(exc).__name__)
            return {"allowed": False, "message": f"Gate xatosi: {type(exc).__name__}"}
        if block is None:
            return {"allowed": True, "message": "Ruxsat berildi."}
        return {"allowed": False, "message": str(block.get("message", "Bloklandi."))}

    def execute(self, event: Event) -> dict[str, Any]:
        verdict = self.propose(event)
        if not verdict["allowed"]:
            return {**verdict, "executed": False}
        fn = self._executors.get(event.proposed_action["capability"])  # type: ignore[index]
        if fn is None:
            return {**verdict, "executed": False, "message": "Ijrochi ro'yxatdan o'tmagan."}
        try:
            return {**verdict, "executed": True, "result": fn(event)}
        except Exception as exc:
            log.warning("executor failed: %s", type(exc).__name__)
            return {**verdict, "executed": False, "message": f"Ijro xatosi: {type(exc).__name__}"}
