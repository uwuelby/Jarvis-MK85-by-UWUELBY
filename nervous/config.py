"""Config loading: config/nervous.json deep-merged over defaults."""
from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = BASE_DIR / "config" / "nervous.json"

DEFAULTS: dict[str, Any] = {
    "cooldown_s": 300,
    "sensors": {
        "hardware": {"enabled": True, "interval_s": 10, "thresholds": {}},
        "clipboard": {"enabled": True, "interval_s": 1.5},
        "night_owl": {"enabled": True, "interval_s": 60},
        "focus_session": {"enabled": True, "interval_s": 60, "break_after_min": 120},
        "server": {"enabled": False, "interval_s": 30, "targets": []},
    },
    "sinks": {
        "console": {"enabled": True},
        "jsonl": {"enabled": True, "path": ""},
        "tts": {"enabled": True},
        "telegram": {"enabled": False, "token": "", "chat_id": "", "min_severity": "CRITICAL"},
    },
}


def deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else CONFIG_PATH
    if p.exists():
        try:
            return deep_merge(DEFAULTS, json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            log.warning("bad nervous config %s: %s", p, exc)
    return copy.deepcopy(DEFAULTS)
