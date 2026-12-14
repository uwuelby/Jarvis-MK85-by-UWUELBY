"""Event model for the Jarvis nervous system."""
from __future__ import annotations

import enum
import time
from dataclasses import dataclass, field
from typing import Any


class Severity(enum.IntEnum):
    INFO = 10
    WARN = 20
    CRITICAL = 30


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(v) for v in value]
    return str(value)


@dataclass
class Event:
    kind: str
    severity: Severity
    title: str
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    source: str = ""
    ts: float = field(default_factory=time.time)
    dedup_key: str | None = None
    proposed_action: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "severity": self.severity.name,
            "title": self.title,
            "message": self.message,
            "data": _json_safe(self.data),
            "source": self.source,
            "ts": float(self.ts),
            "dedup_key": self.dedup_key,
            "proposed_action": _json_safe(self.proposed_action),
        }
