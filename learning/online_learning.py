"""
Online learning scaffold for Jarvis — lightweight autoscaling learner.

This module stores training signals and provides a simple API to update
lightweight models or heuristics based on user feedback. For heavy ML use
cases, integrate PyTorch/TF pipelines here.
"""
from typing import Any, Dict
from pathlib import Path
import json

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def record_signal(key: str, features: Dict[str, Any], label: Any) -> None:
    """Record an observation for later training.

    Stores features/labels as JSON lines for offline training.
    """
    path = MODEL_DIR / f"signals_{key}.ndjson"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"features": features, "label": label}) + "\n")


def lightweight_update(key: str) -> dict:
    """Perform a small heuristic model update from recorded signals.

    Returns a summary dict describing the update. Placeholder.
    """
    # Placeholder: in future, perform incremental training using scikit-learn
    return {"status": "ok", "updated": 0}
