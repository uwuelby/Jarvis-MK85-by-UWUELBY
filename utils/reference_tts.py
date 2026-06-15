"""Нейронная озвучка Jarvis (edge-tts) — чистый русский, без иностранного акцента."""
from __future__ import annotations

import asyncio
import json
import queue
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

_BASE_DIR = Path(__file__).resolve().parent.parent
_CONFIG_PATH = _BASE_DIR / "config" / "api_keys.json"
_DEFAULT_REFERENCE = _BASE_DIR / "assets" / "voices" / "jarvis_reference.wav"
_DEFAULT_EDGE_VOICE = "ru-RU-DmitryNeural"
_JARVIS_RATE = "+5%"
_JARVIS_PITCH = "+0Hz"
_analysis_cache: dict | None = None
_tts_queue: queue.Queue[str | None] = queue.Queue()
_tts_worker_lock = threading.Lock()
_tts_worker_started = False

_LATIN_WORD_RE = re.compile(r"\b[A-Za-z]{2,}\b")
_MARKDOWN_RE = re.compile(r"[*_#`|\[\](){}]")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")

_LATIN_REPLACEMENTS = {
    "ok": "окей",
    "wifi": "вай фай",
    "wi-fi": "вай фай",
    "api": "эй пи ай",
    "ssh": "эс эс эйч",
    "cpu": "си пи ю",
    "gpu": "джи пи ю",
    "ram": "оперативная память",
    "ip": "ай пи",
    "http": "эйч ти ти пи",
    "https": "эйч ти ти пи эс",
    "jarvis": "джарвис",
}


def _load_config() -> dict:
    try:
        if _CONFIG_PATH.exists():
            return json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def is_neural_voice_enabled() -> bool:
    cfg = _load_config()
    if cfg.get("jarvis_use_neural_tts", False) is True:
        return True
    return is_reference_voice_enabled()


def is_reference_voice_enabled() -> bool:
    cfg = _load_config()
    if cfg.get("jarvis_use_reference_voice", False) is False:
        return False
    return get_reference_path().is_file()


def get_reference_path() -> Path:
    cfg = _load_config()
    custom = (cfg.get("jarvis_voice_reference") or "").strip()
    if custom:
        path = Path(custom).expanduser()
        if not path.is_absolute():
            path = _BASE_DIR / path
        if path.is_file():
            return path
    return _DEFAULT_REFERENCE if _DEFAULT_REFERENCE.is_file() else Path()


def get_edge_voice() -> str:
    cfg = _load_config()
    return (cfg.get("jarvis_edge_voice") or _DEFAULT_EDGE_VOICE).strip() or _DEFAULT_EDGE_VOICE


def prepare_russian_speech(text: str) -> str:
    """Подготовка текста для чёткой русской озвучки без латиницы и мусора."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = _MARKDOWN_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("—", ", ").replace("–", ", ")
    for src, dst in _LATIN_REPLACEMENTS.items():
        cleaned = re.sub(rf"\b{re.escape(src)}\b", dst, cleaned, flags=re.IGNORECASE)
    cleaned = _LATIN_WORD_RE.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    cleaned = re.sub(r",\s*,", ",", cleaned)
    return cleaned.strip(" ,.")


def split_sentences(text: str) -> list[str]:
    prepared = prepare_russian_speech(text)
    if not prepared:
        return []
    parts = _SENTENCE_SPLIT_RE.split(prepared)
    return [p.strip() for p in parts if p.strip()]


def get_voice_profile() -> dict:
    cfg = _load_config()
    profile = {
        "rate": (cfg.get("jarvis_edge_rate") or _JARVIS_RATE).strip() or _JARVIS_RATE,
        "pitch": (cfg.get("jarvis_edge_pitch") or _JARVIS_PITCH).strip() or _JARVIS_PITCH,
        "voice": get_edge_voice(),
    }
    if is_reference_voice_enabled():
        ref = analyze_reference()
        if ref.get("rate"):
            profile["rate"] = ref["rate"]
        if ref.get("pitch"):
            profile["pitch"] = ref["pitch"]
    return profile


def analyze_reference() -> dict:
    global _analysis_cache
    if _analysis_cache is not None:
        return _analysis_cache

    cfg = _load_config()
    path = get_reference_path()
    result = {
        "rate": (cfg.get("jarvis_edge_rate") or _JARVIS_RATE).strip() or _JARVIS_RATE,
        "pitch": (cfg.get("jarvis_edge_pitch") or _JARVIS_PITCH).strip() or _JARVIS_PITCH,
        "median_f0": 0.0,
        "duration": 0.0,
    }
    if not path.is_file():
        _analysis_cache = result
        return result

    try:
        import librosa
        import numpy as np

        y, sr = librosa.load(str(path), sr=None, mono=True)
        result["duration"] = float(len(y) / sr) if sr else 0.0
        f0, _, _ = librosa.pyin(y, fmin=60, fmax=260, sr=sr)
        f0_clean = f0[~np.isnan(f0)] if f0 is not None else np.array([])
        if len(f0_clean):
            median_f0 = float(np.median(f0_clean))
            result["median_f0"] = median_f0
            delta = int(max(-8, min(12, (120 - median_f0) / 4)))
            result["rate"] = f"{delta:+d}%"
            pitch_hz = int(max(-6, min(6, (110 - median_f0) / 3)))
            result["pitch"] = f"{pitch_hz:+d}Hz"
    except Exception as exc:
        print(f"[JARVIS] [VOICE] Reference analysis skipped: {exc}", flush=True)

    _analysis_cache = result
    return result


def _play_mp3(path: Path) -> bool:
    uri = path.resolve().as_uri()
    ps = (
        "Add-Type -AssemblyName presentationCore; "
        "$p = New-Object System.Windows.Media.MediaPlayer; "
        f"$p.Open([uri]{json.dumps(uri)}); "
        "$p.Volume = 1.0; "
        "$p.Play(); "
        "$deadline = (Get-Date).AddSeconds(20); "
        "while (-not $p.NaturalDuration.HasTimeSpan -and (Get-Date) -lt $deadline) { "
        "  Start-Sleep -Milliseconds 60 "
        "} "
        "if ($p.NaturalDuration.HasTimeSpan) { "
        "  Start-Sleep -Milliseconds ([int]$p.NaturalDuration.TimeSpan.TotalMilliseconds + 80) "
        "} "
        "$p.Stop(); $p.Close()"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            timeout=90,
            check=False,
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception as exc:
        print(f"[JARVIS] [VOICE] MP3 playback failed: {exc}", flush=True)
        return False


async def _synthesize_edge(text: str, out_path: Path) -> None:
    import edge_tts

    profile = get_voice_profile()
    communicate = edge_tts.Communicate(
        text,
        profile["voice"],
        rate=profile.get("rate", _JARVIS_RATE),
        pitch=profile.get("pitch", _JARVIS_PITCH),
    )
    await communicate.save(str(out_path))


def _synthesize_and_play(text: str) -> bool:
    prepared = prepare_russian_speech(text)
    if not prepared:
        return False

    out = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            out = Path(tmp.name)
        asyncio.run(_synthesize_edge(prepared, out))
        if not out.exists() or out.stat().st_size < 128:
            print("[JARVIS] [VOICE] Neural TTS produced empty audio", flush=True)
            return False
        profile = get_voice_profile()
        print(
            f"[JARVIS] [VOICE] Neural TTS ({profile['voice']}, "
            f"{profile.get('rate', '+0%')}, {profile.get('pitch', '+0Hz')}): {prepared[:70]}",
            flush=True,
        )
        if sys.platform == "win32":
            return _play_mp3(out)
        subprocess.run(["ffplay", "-nodisp", "-autoexit", str(out)], check=False)
        return True
    except Exception as exc:
        print(f"[JARVIS] [VOICE] Neural TTS failed: {exc}", flush=True)
        return False
    finally:
        if out is not None:
            try:
                out.unlink(missing_ok=True)
            except Exception:
                pass


def _tts_queue_worker() -> None:
    while True:
        item = _tts_queue.get()
        try:
            if item is None:
                break
            _synthesize_and_play(item)
        finally:
            _tts_queue.task_done()


def _ensure_tts_worker() -> None:
    global _tts_worker_started
    with _tts_worker_lock:
        if _tts_worker_started:
            return
        threading.Thread(target=_tts_queue_worker, daemon=True, name="Neural-TTS-Queue").start()
        _tts_worker_started = True


def speak_neural(text: str, blocking: bool = True) -> bool:
    """Синтез и воспроизведение текста нейронным русским голосом."""
    if not text or not text.strip():
        return False
    if not is_neural_voice_enabled():
        return False

    sentences = split_sentences(text)
    if not sentences:
        return False

    if blocking:
        ok = False
        for sentence in sentences:
            ok = _synthesize_and_play(sentence) or ok
        return ok

    _ensure_tts_worker()
    for sentence in sentences:
        _tts_queue.put(sentence)
    return True


def speak_reference(text: str, blocking: bool = True) -> bool:
    return speak_neural(text, blocking=blocking)
