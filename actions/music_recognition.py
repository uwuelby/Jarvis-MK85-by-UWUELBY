import json
import os
import tempfile
import wave
from pathlib import Path

import numpy as np
import requests
import sounddevice as sd


BASE_DIR = Path(__file__).resolve().parents[1]
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"


def _load_api_token() -> str:
    for key in ("AUDD_API_TOKEN", "MUSIC_RECOGNITION_API_KEY"):
        value = os.environ.get(key)
        if value:
            return value.strip()

    try:
        if API_CONFIG_PATH.exists():
            data = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            for key in ("audd_api_token", "music_recognition_api_key"):
                value = data.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
    except Exception:
        pass
    return ""


def _record_wav(duration: int, sample_rate: int) -> str:
    duration = max(3, min(int(duration or 8), 20))
    sample_rate = int(sample_rate or 44100)
    audio = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype="float32")
    sd.wait()

    pcm = np.clip(audio.reshape(-1), -1.0, 1.0)
    pcm16 = (pcm * 32767).astype(np.int16)

    tmp = tempfile.NamedTemporaryFile(prefix="jarvis_music_", suffix=".wav", delete=False)
    tmp.close()
    with wave.open(tmp.name, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm16.tobytes())
    return tmp.name


def _format_match(result: dict) -> str:
    artist = result.get("artist") or "неизвестный исполнитель"
    title = result.get("title") or "неизвестный трек"
    album = result.get("album")
    release_date = result.get("release_date")
    song_link = result.get("song_link")

    parts = [f"Музыка распознана: {artist} — {title}."]
    if album:
        parts.append(f"Альбом: {album}.")
    if release_date:
        parts.append(f"Дата релиза: {release_date}.")
    if song_link:
        parts.append(f"Ссылка: {song_link}")
    return "\n".join(parts)


def music_recognition_action(args: dict | None = None) -> str:
    args = args or {}
    action = str(args.get("action", "recognize")).strip().lower()
    if action in {"status", "info"}:
        token_state = "настроен" if _load_api_token() else "не настроен"
        return f"Распознавание музыки доступно. API-ключ Audd: {token_state}."

    token = _load_api_token()
    if not token:
        return (
            "Распознавание музыки готово, но нужен API-ключ. "
            "Добавьте audd_api_token в config/api_keys.json или переменную окружения AUDD_API_TOKEN."
        )

    duration = int(args.get("duration_seconds") or args.get("duration") or 8)
    sample_rate = int(args.get("sample_rate") or 44100)
    wav_path = ""
    try:
        wav_path = _record_wav(duration, sample_rate)
        with open(wav_path, "rb") as audio_file:
            response = requests.post(
                "https://api.audd.io/",
                data={"api_token": token, "return": "apple_music,spotify"},
                files={"file": ("jarvis_music.wav", audio_file, "audio/wav")},
                timeout=30,
            )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        return f"Не удалось распознать музыку: {exc}"
    finally:
        if wav_path:
            try:
                os.remove(wav_path)
            except Exception:
                pass

    if payload.get("status") != "success":
        error = payload.get("error") or payload.get("message") or "сервис не вернул успешный статус"
        return f"Музыка не распознана: {error}."

    result = payload.get("result")
    if not result:
        return "Музыка не распознана. Поднесите микрофон ближе к источнику и попробуйте еще раз."

    return _format_match(result)
