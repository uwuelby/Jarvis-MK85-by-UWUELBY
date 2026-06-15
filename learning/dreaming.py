"""
Offline 'dreaming' loop — consumes recorded signals and trains models while idle.

This module should be scheduled to run when the system is idle or on a different
machine; it reads the ndjson signals created by `online_learning` and performs
batch updates. Currently it's a placeholder that reports available files.
"""
from pathlib import Path
import json

MODEL_DIR = Path(__file__).resolve().parent / "models"


def scan_for_signals():
    return list(MODEL_DIR.glob("signals_*.ndjson"))


def run_dream_cycle():
    files = scan_for_signals()
    report = {str(f): sum(1 for _ in open(f, "r", encoding="utf-8")) for f in files}
    # Placeholder: deserialize and perform batch training here (torch/sklearn)
    return report
