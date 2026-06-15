from pathlib import Path
import json
from datetime import datetime

NEURAL_LOG = Path(__file__).resolve().parent / "neural_interface_log.jsonl"


def _write_log(entry: dict) -> None:
    try:
        with open(NEURAL_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def neural_interface_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    message = str(parameters.get("message", "")).strip()

    if action == "status":
        return (
            "Neural interface module is active as a conceptual channel. "
            "Physical neural link hardware is not available in this host, but thought/command exchange can be simulated through secure message channels."
        )

    if action == "link":
        _write_log({"action": "link", "timestamp": datetime.now().isoformat()})
        return "Neural interface calibration mode initiated. Awaiting compatible hardware or channel."

    if action == "send":
        if not message:
            return "Provide a message to send through the neural interface."
        _write_log({"action": "send", "message": message, "timestamp": datetime.now().isoformat()})
        return f"Neural transmission queued: {message[:120]}"

    if action == "receive":
        _write_log({"action": "receive", "timestamp": datetime.now().isoformat()})
        return "Neural interface read-ready. Incoming signal processing is simulated."

    return "Unknown neural interface action. Use status, link, send, or receive."
