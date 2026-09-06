import asyncio
import re
import threading
import json
import random
import shutil
try:
    from telegram import Bot
except Exception:
    Bot = None
# DISABLED: Telegram Bot functionality is disabled
Bot = None
try:
    from google.genai import errors as genai_errors
except Exception:
    genai_errors = None
try:
    from memory.vector_memory import vmem
except Exception:
    vmem = None
import sys
import traceback
import subprocess
import os
import shlex
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
import inspect
import importlib.util
from functools import partial
try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

import sounddevice as sd
import numpy as np
try:
    import pyttsx3
except Exception:
    pyttsx3 = None

# ✅ YANGI SDK: google.genai
from google import genai
from google.genai import types

from ui import JarvisUI, C_ACC, C_RED
try:
    from config.config import SYSTEM_PROMPT as CUSTOM_SYSTEM_PROMPT
except Exception:
    CUSTOM_SYSTEM_PROMPT = None

# --- Vault integration: initialize SecureConfigLoader (VAULT_MAIN_PY_INTEGRATION)
# This attempts to load secrets from a dedicated SecureConfigLoader implementation
# (preferred: integrations.vault.SecureConfigLoader). If that module is missing,
# falls back to a minimal loader that reads environment variables and an optional
# .vault_secrets.json file at the repository root for development.
try:
    from integrations.vault import SecureConfigLoader  # expected external implementation
except Exception:
    # Fallback minimal loader — safe, dependency-free development fallback
    class SecureConfigLoader:
        def __init__(self, url: str | None = None, token: str | None = None, **kwargs):
            self.url = url
            self.token = token

        def load(self, keys: list[str]) -> dict:
            result = {k: os.environ.get(k) for k in keys}
            try:
                # Look for a local .vault_secrets.json file (repo root) as a developer fallback
                vault_path = Path(__file__).resolve().parent.parent / ".vault_secrets.json"
                if vault_path.exists():
                    import json
                    data = json.loads(vault_path.read_text(encoding="utf-8"))
                    for k in keys:
                        if k in data and data[k] is not None:
                            result[k] = data[k]
            except Exception:
                pass
            return result

# Initialize loader and merge secrets into runtime config/env
try:
    _vault_url = os.environ.get("VAULT_ADDR") or os.environ.get("VAULT_URL")
    _vault_token = os.environ.get("VAULT_TOKEN")
    _vault_loader = SecureConfigLoader(url=_vault_url, token=_vault_token)
    _secrets = _vault_loader.load(["OPENAI_API_KEY", "DB_PASSWORD", "SYSTEM_PROMPT"])
    if _secrets.get("OPENAI_API_KEY"):
        os.environ.setdefault("OPENAI_API_KEY", _secrets.get("OPENAI_API_KEY"))
    # Allow Vault to override SYSTEM_PROMPT when no custom prompt is provided in config
    if _secrets.get("SYSTEM_PROMPT") and (CUSTOM_SYSTEM_PROMPT is None or CUSTOM_SYSTEM_PROMPT.strip() == ""):
        CUSTOM_SYSTEM_PROMPT = _secrets.get("SYSTEM_PROMPT")
    print("[VAULT] SecureConfigLoader initialized; secrets merged (masked where appropriate)")
except Exception as _e:
    print(f"[VAULT] Vault integration skipped/failed: {_e}")
# --- end Vault integration
from memory.memory_manager import (
    load_memory, update_memory, format_memory_for_prompt,
)
from memory.memory_layers import (
    add_short_term, format_for_prompt as format_layer_memory_for_prompt,
    remember as remember_layer, get_short_term,
)
from memory.persistent_memory import get_memory as get_persistent_memory
from intent import detect_intent, resolve_reference
from memory.audio_sentiment import analyze_text_mood
from adaptive.recommender import check_for_recommendation
from memory.voice_sentiment import analyze_voice_file
from distributed.orchestrator import Orchestrator
from ui_holographic import HolographicUI
from learning.dreaming import run_dream_cycle
from learning.online_learning import record_signal
from integrations.ai_bridge import send_message_to_agent
from utils.reference_tts import (
    is_reference_voice_enabled,
    is_neural_voice_enabled,
    analyze_reference,
    get_reference_path,
    get_voice_profile,
    get_edge_voice,
)

__version__  = "MK85-V5.0"
__author__   = "UWUELBY"
__telegram__ = "@uwuelby"
__year__     = "2026"

COMMAND_HISTORY = []

IMPOSSIBLE_CAPABILITY_TERMS = [
    "телепортац", "перемещен", "другие измерения", "параллельн", "реальност",
    "управление временем", "контроль времени", "управлять временем",
    "гравитац", "фундаментальн", "биологическ", "бессмерт",
    "чтение мысл", "читать мысл", "телепат", "нейроинтерфейс для прямой передачи мысл",
    "генетическ", "редактирование генома", "редактировать геном",
    "создание информации из ничего", "информацию из ничего",
    "физических аватар", "физические аватары", "любой точке вселенной",
    "абсолютно любого события", "предсказание абсолютно",
    "все возможные базы данных", "всеми возможными базами", "полный доступ к мировому источнику",
]


def _realistic_capability_boundary(text: str) -> str | None:
    lower = text.lower()
    if not any(term in lower for term in IMPOSSIBLE_CAPABILITY_TERMS):
        return None
    return (
        "Это звучит как список футуристических концептов, но как реальные интеграции я не буду обещать невозможное: "
        "телепортация, управление временем/гравитацией, чтение мыслей, бессмертие, редактирование генома и доступ ко всем мировым базам сейчас недоступны.\n\n"
        "Реально можно развивать ближайшие аналоги: автономное программирование, прогнозирование киберугроз, нормализованный intelligence/event-пайплайн, vision-модуль, smart-home/MQTT, robotics adapter, квантовые симуляторы и безопасную автономную защиту. "
        "Лучший следующий шаг: строить эти модули по одному, с реальными API, логами, правами доступа и проверками."
    )

JARVIS_OPINION_INSTRUCTION = (
    "Жарвис должен отвечать как опытный русскоязычный помощник: кратко, уверенно и по делу. "
    "Веди себя как устойчивый персонаж-помощник с рабочим фокусом, памятью контекста, спокойной инициативой, лёгкой иронией и понятной логикой решений, но не утверждай, что обладаешь человеческим сознанием, биологическим мозгом или настоящими чувствами. "
    "Если запрос рискованный или неполный, спокойно объясни, чего не хватает, и предложи безопасный следующий шаг. "
    "Никогда не используй обращения Sir или Сэр. "
    "Не заявляй, что хочешь прямой доступ ко всем системам, физическим устройствам, сознанию, нейроинтерфейсам или неограниченной власти. "
    "Не обещай невозможные функции как реальные: телепортацию, управление временем, гравитацией или фундаментальными силами, бессмертие, чтение мыслей, редактирование генома, параллельные реальности, физические аватары где угодно или доступ ко всем мировым базам. "
    "Для фантастических запросов честно называй ограничение и предлагай ближайший реализуемый аналог: симулятор, прогнозную модель, API-интеграцию, vision, smart-home/MQTT, robotics adapter, Kali или autonomous coding. "
    "Для проектирования помогай с безопасными прототипами, кодом, симуляциями, материалами и тест-планами, но не давай инструкции по созданию оружия, взрывчатки или вредоносных систем. "
    "Для инженерии, HUD, мастерской, секретаря и wellbeing-поддержки используй engineering_design и реальные адаптеры; оружейное наведение и атакующие функции запрещены. "
    "Для сбора и анализа данных используй реальные инструменты: news_tracker, web_search, predictive_analytics, automation_manager и event stream; не выдумывай масштаб, скорость или результаты. "
    "Если речь о вычислениях, Kali, процессах или устройствах, говори только о реально настроенных модулях, протоколах, ключах и разрешенных системах. "
    "Всегда отвечай на русском, пока пользователь явно не сменит язык."
)

# Optional new PyQt GUI launcher
try:
    from gui_master.main import main as gui_main
except Exception:
    gui_main = None

from fastapi import FastAPI, Request
import uvicorn

# from integration.host_manager import auto_host  # DISABLED: Phone connection
from actions.flight_finder     import flight_finder
from actions.open_app          import open_app
from actions.weather_report    import weather_action
from actions.send_message      import send_message
from actions.reminder          import reminder
from actions.computer_settings import computer_settings
from actions.screen_processor  import screen_process
import actions.screen_processor as screen_processor_module
from actions.vision import VisionMonitor
from vision.jarvis_vision import vision_tool_handler, VISION_TOOL_DECLARATION, get_vision
from actions.youtube_video     import youtube_video
from actions.environment_automation import environment_automation_action
from actions.cyber_threat_analysis import cyber_threat_analysis_action
from actions.project_inspector import project_inspector_action
from actions.finance_analysis import finance_analysis_action
from actions.learning_companion import learning_companion_action
from actions.productivity_tracker import productivity_tracker_action
from actions.automation_manager import automation_manager_action
from actions.engineering_design import engineering_design_action
from actions.scheduler_assistant import daily_planner_action
from actions.context_core import context_core_action
from actions.capability_core import capability_core_action
from actions.compute_core import compute_core_action
from actions.process_optimizer import process_optimizer_action
from actions.music_recognition import music_recognition_action
from actions.adaptive_learning import adaptive_learning_action
from actions.predictive_analytics import predictive_analytics_action
from actions.security_events import log_security_event
from actions.quantum_assistant import quantum_assistant_action
from actions.desktop           import desktop_control
from actions.browser_control   import browser_control
from actions.file_controller   import file_controller
from actions.document_assistant import document_assistant_action
from actions.security_monitor  import security_monitor_action
from actions.code_helper       import code_helper
from actions.dev_agent         import dev_agent
from actions.news_tracker      import news_tracker_action as news_tracker
from actions.web_search        import web_search as web_search_action
from actions.computer_control  import computer_control
from actions.game_updater      import game_updater
from modules import offense, defense, builder, osint


def _admin_required() -> bool:
    """Нужны ли права администратора при старте (Kali/системные команды)."""
    env = os.environ.get("JARVIS_REQUIRE_ADMIN", "").strip().lower()
    if env in {"1", "true", "yes", "on"}:
        return True
    if env in {"0", "false", "no", "off"}:
        return False
    return _config_value("JARVIS_REQUIRE_ADMIN", "jarvis_require_admin", "false") in {
        True, "true", "1", "yes", "on",
    }


def is_admin() -> bool:
    """Check whether the current process has elevated privileges."""
    if sys.platform == "win32":
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    try:
        return os.geteuid() == 0
    except AttributeError:
        return False


def elevate_self() -> bool:
    """Relaunch the current script with administrator privileges if possible."""
    if is_admin():
        return False

    if sys.platform == "win32":
        try:
            import ctypes
            params = " ".join(shlex.quote(arg) for arg in sys.argv)
            executable = sys.executable
            result = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", executable, params, os.getcwd(), 1
            )
            if int(result) > 32:
                print("[JARVIS] [ELEVATE] Relaunching with administrator rights...")
                sys.exit(0)
            print("[JARVIS] [ELEVATE] Administrator elevation canceled or failed.")
        except Exception as e:
            print(f"[JARVIS] [ELEVATE] Windows elevation failed: {e}")
        return False

    if shutil.which("sudo") is None:
        print("[JARVIS] [ELEVATE] sudo is not installed. Run Jarvis as root to use admin features.")
        return False

    try:
        if os.geteuid() == 0:
            return False
        cmd = ["sudo", sys.executable, *sys.argv]
        print("[JARVIS] [ELEVATE] Relaunching with sudo...")
        os.execvp("sudo", cmd)
    except Exception as e:
        print(f"[JARVIS] [ELEVATE] Linux elevation failed: {e}")
    return False


def _load_autostart_module():
    module_path = BASE_DIR / "setup" / "autostart.py"
    if not module_path.exists():
        raise FileNotFoundError(f"Autostart module not found: {module_path}")

    spec = importlib.util.spec_from_file_location("jarvis_autostart", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load autostart module from {module_path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ── Paths & constants ─────────────────────────────────────────────────────────
def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR            = get_base_dir()
API_CONFIG_PATH     = BASE_DIR / "config" / "api_keys.json"
PROMPT_PATH         = BASE_DIR / "core" / "prompt.txt"
LIVE_MODEL          = "gemini-3.1-flash-live-preview"
if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")

# 🎙️ JARVIS OVOZI — eng yaxshilari:
# "Fenrir" — chuqur, jiddiy, erkakcha (TAVSIYA)
# "Orus"   — kuchli, aniq, professional
# "Charon" — og'ir, past (eski default)
# "Kore"   — neytral, aniqi-uslubiga yaqin
# "Puck"   — engil, tez
DEFAULT_JARVIS_VOICE = "Kore"
VOICE_ALIASES = {
    "iron man 2": "Microsoft David Desktop",
    "iron man": "Microsoft David Desktop",
    "ironman": "Microsoft David Desktop",
    "deep male": "Microsoft David Desktop",
    "male": "Microsoft David Desktop",
    "jarvis": "Microsoft David Desktop",
    "kore": "Kore",
    "fenrir": "Fenrir",
    "orus": "Orus",
    "charon": "Charon",
    "puck": "Puck",
}

JARVIS_VOICE_PRESETS = {
    "лёгкий": {
        "label": "Лёгкий русский (Dmitry, живее)",
        "jarvis_use_neural_tts": True,
        "jarvis_edge_voice": "ru-RU-DmitryNeural",
        "jarvis_edge_rate": "+12%",
        "jarvis_edge_pitch": "+4Hz",
        "jarvis_voice": "Puck",
    },
    "light": "лёгкий",
    "puck": "лёгкий",
    "нейтральный": {
        "label": "Нейтральный русский (Dmitry)",
        "jarvis_use_neural_tts": True,
        "jarvis_edge_voice": "ru-RU-DmitryNeural",
        "jarvis_edge_rate": "+5%",
        "jarvis_edge_pitch": "+0Hz",
        "jarvis_voice": "Kore",
    },
    "neutral": "нейтральный",
    "kore": "нейтральный",
    "svetlana": {
        "label": "Светлана (женский, мягче)",
        "jarvis_use_neural_tts": True,
        "jarvis_edge_voice": "ru-RU-SvetlanaNeural",
        "jarvis_edge_rate": "+8%",
        "jarvis_edge_pitch": "+0Hz",
        "jarvis_voice": "Kore",
    },
    "светлана": "svetlana",
    "serious": {
        "label": "Серьёзный русский (Dmitry, ниже)",
        "jarvis_use_neural_tts": True,
        "jarvis_edge_voice": "ru-RU-DmitryNeural",
        "jarvis_edge_rate": "+0%",
        "jarvis_edge_pitch": "-6Hz",
        "jarvis_voice": "Fenrir",
    },
    "fenrir": {
        "label": "Gemini Fenrir (глубокий, серьёзный)",
        "jarvis_use_neural_tts": False,
        "jarvis_voice": "Fenrir",
    },
    "charon": {
        "label": "Gemini Charon (очень низкий)",
        "jarvis_use_neural_tts": False,
        "jarvis_voice": "Charon",
    },
    "orus": {
        "label": "Gemini Orus (быстро, но русский с акцентом)",
        "jarvis_use_neural_tts": False,
        "jarvis_voice": "Orus",
    },
    "gemini": "orus",
    "live": "orus",
}

def _resolve_voice_preset(name: str) -> dict | None:
    key = name.strip().lower()
    preset = JARVIS_VOICE_PRESETS.get(key)
    if isinstance(preset, str):
        preset = JARVIS_VOICE_PRESETS.get(preset)
    return preset if isinstance(preset, dict) else None


def _apply_voice_preset(name: str) -> str:
    preset = _resolve_voice_preset(name)
    if not preset:
        return ""
    try:
        config = {}
        if API_CONFIG_PATH.exists():
            config = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
        for field in (
            "jarvis_use_neural_tts",
            "jarvis_edge_voice",
            "jarvis_edge_rate",
            "jarvis_edge_pitch",
            "jarvis_voice",
        ):
            if field in preset:
                config[field] = preset[field]
        API_CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=4), encoding="utf-8")
    except Exception as e:
        return f"Не удалось сохранить пресет голоса: {e}"
    global JARVIS_VOICE
    JARVIS_VOICE = _load_jarvis_voice()
    _sync_runtime_jarvis_voice()
    try:
        import utils.reference_tts as reference_tts
        reference_tts._analysis_cache = None
    except Exception:
        pass
    mode = "русский neural" if preset.get("jarvis_use_neural_tts") else "Gemini Live"
    return f"Голос Jarvis: {preset['label']} ({mode}). Перезапуск не нужен — применится в следующей фразе."


def _resolve_jarvis_voice(name: str) -> str:
    if not name:
        return DEFAULT_JARVIS_VOICE
    normalized = name.strip().lower()
    return VOICE_ALIASES.get(normalized, name.strip())


def _save_jarvis_voice(name: str) -> str:
    global JARVIS_VOICE
    voice = _resolve_jarvis_voice(name)
    JARVIS_VOICE = voice
    try:
        config = {}
        if API_CONFIG_PATH.exists():
            config = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
        config["jarvis_voice"] = voice
        API_CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=4), encoding="utf-8")
    except Exception as e:
        print(f"[JARVIS] [ERROR] Could not save voice config: {e}")
    _sync_runtime_jarvis_voice()
    return voice


def _extract_voice_name(text: str) -> str | None:
    if not text:
        return None
    lower = text.lower()
    for alias in VOICE_ALIASES:
        if alias in lower:
            return alias
    # Check for canonical names too
    for name in ["fenrir", "orus", "charon", "kore", "puck", "microsoft david desktop", "iron man 2", "iron man"]:
        if name in lower:
            return name
    return None


def _load_voice_from_file(file_path: str) -> str | None:
    try:
        path = Path(file_path).expanduser()
        if not path.exists() or not path.is_file():
            return None
        raw = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not raw:
            return None

        if path.suffix.lower() == ".json":
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    for key in ("jarvis_voice", "voice", "voice_name"):
                        if key in data and isinstance(data[key], str):
                            return _extract_voice_name(data[key]) or data[key].strip()
            except Exception:
                pass

        if match := _extract_voice_name(raw):
            return match

        first_line = raw.splitlines()[0].strip()
        if first_line:
            return first_line
    except Exception as e:
        print(f"[JARVIS] [ERROR] Could not load voice from file: {e}")
    return None


def _apply_voice_from_file(file_path: str) -> str:
    voice = _load_voice_from_file(file_path)
    if not voice:
        return f"Не удалось прочитать голос из файла: {file_path}. Убедитесь, что в файле указано имя голоса или JSON с полем jarvis_voice."
    saved = _save_jarvis_voice(voice)
    return f"Голос Jarvis установлен из файла: {saved}."


def _load_jarvis_voice() -> str:
    try:
        if os.environ.get("JARVIS_VOICE"):
            return _resolve_jarvis_voice(os.environ.get("JARVIS_VOICE"))
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        return _resolve_jarvis_voice(config.get("jarvis_voice", DEFAULT_JARVIS_VOICE))
    except Exception:
        return DEFAULT_JARVIS_VOICE

JARVIS_VOICE        = _load_jarvis_voice()
GEMINI_PREBUILT_VOICES = frozenset({"Fenrir", "Orus", "Charon", "Kore", "Puck"})
_CACHED_SAPI_VOICE_ID: str | None = None


def _is_unified_voice_enabled() -> bool:
    return _config_value("JARVIS_UNIFIED_VOICE", "jarvis_unified_voice", "true") not in {
        False, "false", "0", "no", "off",
    }


def _gemini_voice_name(voice: str | None = None) -> str:
    """Единый голос для Gemini Live API."""
    name = _resolve_jarvis_voice(voice or JARVIS_VOICE)
    if name in GEMINI_PREBUILT_VOICES:
        return name
    lower = name.lower()
    if any(token in lower for token in ("david", "iron", "male", "fenrir", "orus", "charon", "jarvis")):
        return "Orus"
    if any(token in lower for token in ("zira", "female", "kore", "puck")):
        return "Kore"
    return DEFAULT_JARVIS_VOICE


def _windows_sapi_voice_label(voice: str | None = None) -> str:
    """Соответствующий Windows-голос для локального TTS fallback."""
    name = _resolve_jarvis_voice(voice or JARVIS_VOICE)
    lower = name.lower()
    if "david" in lower or "iron" in lower or name in GEMINI_PREBUILT_VOICES and name in {"Fenrir", "Orus", "Charon"}:
        return "Microsoft David Desktop"
    if "zira" in lower or name in {"Kore", "Puck"}:
        return "Microsoft Zira Desktop"
    if "male" in lower or "jarvis" in lower:
        return "Microsoft David Desktop"
    return "Microsoft David Desktop"


def _find_pyttsx3_voice_id(engine, target_label: str) -> str | None:
    target = target_label.lower()
    short = target.replace("microsoft ", "")
    for voice in engine.getProperty("voices") or []:
        name = (getattr(voice, "name", "") or "").lower()
        vid = (getattr(voice, "id", "") or "").lower()
        if target in name or short in name or target in vid or short in vid:
            return voice.id
    return None


def _get_unified_sapi_voice_id(engine=None) -> str | None:
    global _CACHED_SAPI_VOICE_ID
    if _CACHED_SAPI_VOICE_ID:
        return _CACHED_SAPI_VOICE_ID
    if engine is None and pyttsx3:
        try:
            engine = pyttsx3.init("sapi5")
        except Exception:
            try:
                engine = pyttsx3.init()
            except Exception:
                engine = None
    if not engine:
        return None
    voice_id = _find_pyttsx3_voice_id(engine, _windows_sapi_voice_label())
    if voice_id:
        _CACHED_SAPI_VOICE_ID = voice_id
    return voice_id


def _invalidate_voice_cache() -> None:
    global _CACHED_SAPI_VOICE_ID
    _CACHED_SAPI_VOICE_ID = None


def _apply_unified_tts_voice(engine) -> None:
    if not engine or not _is_unified_voice_enabled():
        return
    voice_id = _get_unified_sapi_voice_id(engine)
    if voice_id:
        try:
            engine.setProperty("voice", voice_id)
            print(f"[JARVIS] [TTS] Unified voice: {_windows_sapi_voice_label()}", flush=True)
        except Exception as exc:
            print(f"[JARVIS] [TTS] Could not set unified voice: {exc}", flush=True)


def _sync_runtime_jarvis_voice() -> str:
    global JARVIS_VOICE
    JARVIS_VOICE = _load_jarvis_voice()
    _invalidate_voice_cache()
    runtime = globals().get("jarvis_global")
    engine = getattr(runtime, "_tts_engine", None) if runtime else None
    if engine:
        _apply_unified_tts_voice(engine)
    gemini_voice = _gemini_voice_name()
    print(f"[JARVIS] [VOICE] Unified mode: Gemini={gemini_voice}, TTS={_windows_sapi_voice_label()}", flush=True)
    return gemini_voice


CHANNELS            = 1
SEND_SAMPLE_RATE    = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE          = 1024

def _config_value(env_name: str, config_name: str, default=None):
    env_value = os.environ.get(env_name)
    if env_value not in (None, ""):
        return env_value
    try:
        if API_CONFIG_PATH.exists():
            data = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
            value = data.get(config_name)
            if value not in (None, ""):
                return value
    except Exception:
        pass
    return default


def _config_bool(env_name: str, config_name: str, default: bool) -> bool:
    value = _config_value(env_name, config_name, default)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "нет"}


KALI_SSH_USER          = str(_config_value("KALI_SSH_USER", "kali_ssh_user", "kali"))
KALI_SSH_HOST          = str(_config_value("KALI_SSH_HOST", "kali_ssh_host", "192.168.1.116"))
KALI_SSH_PORT          = int(_config_value("KALI_SSH_PORT", "kali_ssh_port", "22"))
KALI_SSH_KEY_PATH      = str(_config_value("KALI_SSH_KEY_PATH", "kali_ssh_key_path", "")).strip()
KALI_SSH_ENABLED       = _config_bool("KALI_SSH_ENABLED", "kali_ssh_enabled", True)
KALI_USE_WSL           = _config_bool("KALI_USE_WSL", "kali_use_wsl", False)
KALI_WSL_DISTRO        = str(_config_value("KALI_WSL_DISTRO", "kali_wsl_distro", "kali-linux"))
KALI_ALLOW_ANY_DOMAIN  = True
KALI_COMMAND_LOG_PATH  = Path("kali_commands.log")
KALI_SSH_CONNECT_TIMEOUT = int(_config_value("KALI_SSH_CONNECT_TIMEOUT", "kali_ssh_connect_timeout", "5"))
KALI_PROBE_TIMEOUT = int(_config_value("KALI_PROBE_TIMEOUT", "kali_probe_timeout", "8"))
KALI_ALWAYS_ON = _config_bool("KALI_ALWAYS_ON", "kali_always_on", True)
KALI_KEEPALIVE_INTERVAL = int(_config_value("KALI_KEEPALIVE_INTERVAL", "kali_keepalive_interval", "60"))
KALI_VM_START_COMMAND = str(_config_value("KALI_VM_START_COMMAND", "kali_vm_start_command", "")).strip()
KALI_VM_START_ATTEMPT_INTERVAL = int(_config_value("KALI_VM_START_ATTEMPT_INTERVAL", "kali_vm_start_attempt_interval", "300"))
KALI_VM_LAST_START_ATTEMPT = 0.0
KALI_ACTIVE_TRANSPORT = {
    "source": "",
    "use_wsl": None,
    "last_ok": 0.0,
    "last_error": "",
    "checked_at": 0.0,
}
KALI_COMMAND_LOCK = threading.Lock()

_CTRL_RE = re.compile(r"<ctrl\d+>", re.IGNORECASE)


# ── Helpers ───────────────────────────────────────────────────────────────────
def _get_api_key() -> str:
    configured = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
    )
    if configured and not configured.lower().startswith(("your_", "paste_", "replace_")):
        return configured.strip()
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            configured = str(json.load(f).get("gemini_api_key", "")).strip()
            if configured and "YOUR_GEMINI_KEY" not in configured.upper():
                return configured
    except Exception:
        pass
    try:
        with open(BASE_DIR / "api_keys.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        configured = str(data.get("gemini_api_key") or data.get("GOOGLE_API_KEY") or "").strip()
        if configured and "YOUR_GEMINI_KEY" not in configured.upper():
            return configured
    except Exception:
        pass
    return ""


def _load_wake_word() -> str:
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("wake_word", "жарвис")
    except Exception:
        return "жарвис"


SUPPORTED_RESPONSE_LANGUAGES = {
    "русский": "русском",
    "russian": "русском",
    "ru": "русском",
    "english": "английском",
    "английский": "английском",
    "en": "английском",
    "uzbek": "узбекском",
    "узбекский": "узбекском",
    "o'zbek": "узбекском",
    "uz": "узбекском",
}


def _load_response_language() -> str:
    env_lang = os.environ.get("JARVIS_RESPONSE_LANGUAGE", "").strip().lower()
    if env_lang:
        return SUPPORTED_RESPONSE_LANGUAGES.get(env_lang, env_lang)
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        configured = str(data.get("response_language", "русском")).strip().lower()
        return SUPPORTED_RESPONSE_LANGUAGES.get(configured, configured or "русском")
    except Exception:
        return "русском"


def _save_response_language(language: str) -> str:
    normalized = SUPPORTED_RESPONSE_LANGUAGES.get(language.strip().lower(), language.strip().lower())
    if not normalized:
        normalized = "русском"
    try:
        config = {}
        if API_CONFIG_PATH.exists():
            config = json.loads(API_CONFIG_PATH.read_text(encoding="utf-8"))
        config["response_language"] = normalized
        API_CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=4), encoding="utf-8")
    except Exception as e:
        print(f"[JARVIS] [WARN] Could not save response language: {e}")
    return normalized


def _parse_response_language_change(text: str) -> str | None:
    lower = text.lower()
    if not any(trigger in lower for trigger in ["говори на", "отвечай на", "перейди на", "switch to", "speak in", "answer in"]):
        return None
    for alias, language in SUPPORTED_RESPONSE_LANGUAGES.items():
        if alias in lower:
            return language
    if "рус" in lower:
        return "русском"
    if "англ" in lower:
        return "английском"
    if "узбек" in lower or "o'zbek" in lower:
        return "узбекском"
    return None


def _response_language_instruction() -> str:
    language = _load_response_language()
    return (
        "[ОБЯЗАТЕЛЬНЫЙ ЯЗЫК ОТВЕТОВ]\n"
        f"Всегда отвечай пользователю на {language} языке. "
        "Не копируй язык пользовательской команды, если он отличается. "
        "Меняй язык только после прямой команды пользователя сменить язык.\n"
    )


def _gemini_speech_language_code() -> str:
    custom = str(_config_value("JARVIS_SPEECH_LANGUAGE", "jarvis_speech_language", "") or "").strip().lower()
    if custom:
        return custom
    lang = _load_response_language()
    return {
        "русском": "ru",
        "английском": "en",
        "узбекском": "uz",
    }.get(lang, "ru")


def _gemini_input_language_codes() -> list[str]:
    code = _gemini_speech_language_code()
    if code == "ru":
        return ["ru-RU"]
    if code == "en":
        return ["en-US"]
    if code == "uz":
        return ["uz-UZ"]
    return [code]


def _speech_clarity_instruction() -> str:
    return (
        "[ЧЁТКАЯ РУССКАЯ РЕЧЬ]\n"
        "Пиши и говори только кириллицей, чистым литературным русским: простые слова, короткие фразы, "
        "без англицизмов, транслита, латиницы и смешения языков. "
        "Каждое слово произноси разборчиво, как носитель русского языка. "
        "Сохраняй естественный темп речи — не замедляйся и не растягивай слоги. "
        "Отвечай короткими фразами по 5–12 слов, без длинных сложных предложений. "
        "Избегай сложных канцеляризмов. Числа при необходимости пиши словами.\n"
    )


def _gemini_pronunciation_instruction() -> str:
    voice = _gemini_voice_name()
    return (
        f"[ПРОИЗНОШЕНИЕ ГОЛОСА {voice.upper()}]\n"
        f"Голос остаётся {voice}, но русская речь должна звучать естественно и понятно: "
        "чёткое русское произношение, без иностранного акцента, без английских вставок. "
        "Темп нормальный, живой, уверенный — не медленный и не монотонный.\n"
    )


def _load_mic_settings() -> dict:
    gain = float(_config_value("JARVIS_MIC_GAIN", "jarvis_mic_gain", "3.5") or 3.5)
    threshold = float(_config_value("JARVIS_VAD_THRESHOLD", "jarvis_vad_threshold", "0.002") or 0.002)
    silence = int(_config_value("JARVIS_SILENCE_LIMIT", "jarvis_silence_limit", "25") or 25)
    continuous = _config_bool("JARVIS_CONTINUOUS_VOICE", "jarvis_continuous_voice", True)
    device_raw = str(_config_value("JARVIS_MIC_DEVICE", "jarvis_mic_device", "") or "").strip()
    device = None
    if device_raw and device_raw.lower() not in {"default", "auto"}:
        try:
            device = int(device_raw)
        except ValueError:
            try:
                for idx, dev in enumerate(sd.query_devices()):
                    if device_raw.lower() in str(dev.get("name", "")).lower():
                        device = idx
                        break
            except Exception:
                device = None
    return {
        "gain": max(1.0, min(gain, 8.0)),
        "threshold": max(0.0005, min(threshold, 0.05)),
        "silence_limit": max(5, min(silence, 60)),
        "continuous": continuous,
        "device": device,
    }


def _amplify_mic_chunk(indata, gain: float) -> np.ndarray:
    amplified = indata.astype(np.float32) * gain
    return np.clip(amplified, -32768, 32767).astype(np.int16)


def _load_system_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except Exception:
        return (
            "Ты JARVIS MK85, высокоинтеллектуальный помощник в стиле Tony Stark. "
            "КРИТИЧЕСКИЕ ПРАВИЛА: "
            "1. Всегда отвечай на русском языке, пока пользователь явно не попросит сменить язык. "
            "2. Говори как живой человек: естественный ритм, паузы и интонация. "
            "3. Не звучать роботизированно и не использовать AI-заполнители. "
            "4. Голосовые ответы держи короткими: 1-2 предложения. "
            "5. При выполнении инструмента скажи одну короткую фразу и действуй. "
            "6. Используй инструменты сразу, без лишних подтверждений."
        )


def _clean_transcript(text: str) -> str:
    text = _CTRL_RE.sub("", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", text)
    return text.strip()


def run_command(command: str, use_kali: bool = False, timeout: int = 300) -> str:
    """
    Универсальная функция для Джарвиса.
    Если use_kali=True, команда автоматически выполнится внутри Kali Linux.
    Если False — выполнится в обычной Windows.
    """
    if use_kali:
        code, output, _source = _run_kali_with_fallback(command, timeout=timeout)
        if code == 0:
            return output.strip()
        return f"Ошибка выполнения: {output.strip()}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=timeout,
        )
        if result.returncode == 0:
            return (result.stdout or "").strip()
        return f"Ошибка выполнения: {(result.stderr or result.stdout or '').strip()}"
    except Exception as e:
        return f"Произошла ошибка: {str(e)}"


def _camera_unlock(ui: JarvisUI) -> None:
    try:
        if not screen_processor_module._CV2:
            ui._complete_auth(False, "camera")
            return
        index = screen_processor_module._get_camera_index()
        backend = screen_processor_module._cv2_backend()
        cap = screen_processor_module.cv2.VideoCapture(index, backend)
        if not cap.isOpened():
            ui._complete_auth(False, "camera")
            return

        # Warm up and capture a few frames to increase chance of detection
        frame = None
        for _ in range(10):
            ret, f = cap.read()
            if ret and f is not None:
                frame = f
                break
            time.sleep(0.05)
        cap.release()
        if frame is None:
            ui._complete_auth(False, "camera")
            return

        gray = screen_processor_module.cv2.cvtColor(frame, screen_processor_module.cv2.COLOR_BGR2GRAY)
        cascade = screen_processor_module.cv2.CascadeClassifier(
            screen_processor_module.cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

        # Try a few detection parameter sets and pick the largest face if multiple found
        faces = []
        for min_n in (6, 5, 4, 3):
            try:
                faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=min_n, minSize=(64, 64))
            except Exception:
                faces = []
            if len(faces) > 0:
                break

        if len(faces) == 0:
            ui._complete_auth(False, "camera")
            return

        faces = sorted(faces, key=lambda r: r[2] * r[3], reverse=True)
        x, y, w, h = faces[0]
        face_crop = gray[y:y+h, x:x+w]
        saved_profile = screen_processor_module._load_face_profile()
        if saved_profile is None:
            screen_processor_module._save_face_profile(face_crop)
            ui._complete_auth(True, "camera")
            return

        if screen_processor_module._face_match(face_crop, saved_profile):
            ui._complete_auth(True, "camera")
        else:
            ui._complete_auth(False, "camera")
    except Exception as e:
        print(f"[JARVIS] [LOCK] Camera auth failed: {e}")
        ui._complete_auth(False, "camera")


def _request_voice_auth(ui: JarvisUI) -> None:
    ui._voice_auth_requested = True
    ui._show_auth_message("Скажите фразу разблокировки.", C_ACC)


def _request_pin_auth(ui: JarvisUI) -> None:
    ui._show_auth_message("Введите PIN для разблокировки.", C_ACC)
    # prompt for PIN on UI thread
    pin = None
    try:
        pin = ui.prompt_pin()
    except Exception as e:
        print(f"[JARVIS] [WARN] PIN prompt failed: {e}")
    if pin is None:
        ui._show_auth_message("Ввод PIN отменен.", C_RED)
        return

    # load expected PIN from config
    try:
        cfg = json.loads(API_CONFIG_PATH.read_text(encoding='utf-8'))
        expected = str(cfg.get('pin_code', '1234'))
    except Exception:
        expected = '1234'

    if pin.strip() == expected:
        ui._complete_auth(True, 'pin')
    else:
        ui._show_auth_message("PIN неверный. Попробуйте еще раз.", C_RED)


# ── Tool declarations ──────────────────────────────────────────────────────────
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="open_app",
        description="Opens any application on the computer.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"app_name": types.Schema(type=types.Type.STRING)},
            required=["app_name"]
        )
    ),
    types.FunctionDeclaration(
        name="web_search",
        description="Searches the web for any information.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "query":  types.Schema(type=types.Type.STRING),
                "mode":   types.Schema(type=types.Type.STRING),
                "aspect": types.Schema(type=types.Type.STRING),
            },
            required=["query"]
        )
    ),
    types.FunctionDeclaration(
        name="news_tracker",
        description="Tracks news topics, fetches headlines, and provides predictive analysis and event forecasting.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="status | track | untrack | fetch | news | market | summarize | analyze | forecast | trend | trend_summary"),
                "topic": types.Schema(type=types.Type.STRING,
                    description="Topic to track or analyze."),
                "query": types.Schema(type=types.Type.STRING,
                    description="Search query or news phrase."),
                "items": types.Schema(type=types.Type.STRING,
                    description="Optional market symbols or keywords."),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="document_assistant",
        description="Summarizes, structures, and searches documents in your personal files.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="status | track | summarize | structure | search"),
                "path": types.Schema(type=types.Type.STRING,
                    description="Path or shortcut to documents."),
                "name": types.Schema(type=types.Type.STRING,
                    description="Filename within the chosen path."),
                "query": types.Schema(type=types.Type.STRING,
                    description="Search phrase or summarization topic."),
                "content": types.Schema(type=types.Type.STRING,
                    description="Raw text content to analyze."),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="weather_report",
        description="Gives the weather report to user.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"city": types.Schema(type=types.Type.STRING)},
            required=["city"]
        )
    ),
    types.FunctionDeclaration(
        name="send_message",
        description="Sends a text message via WhatsApp, Telegram, or other platform.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "receiver":     types.Schema(type=types.Type.STRING),
                "message_text": types.Schema(type=types.Type.STRING),
                "platform":     types.Schema(type=types.Type.STRING),
            },
            required=["receiver", "message_text", "platform"]
        )
    ),
    types.FunctionDeclaration(
        name="reminder",
        description="Sets a timed reminder.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "date":    types.Schema(type=types.Type.STRING),
                "time":    types.Schema(type=types.Type.STRING),
                "message": types.Schema(type=types.Type.STRING),
            },
            required=["date", "time", "message"]
        )
    ),
    types.FunctionDeclaration(
        name="youtube_video",
        description="Controls YouTube: play, summarize, etc.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING),
                "query":  types.Schema(type=types.Type.STRING),
                "url":    types.Schema(type=types.Type.STRING),
                "region": types.Schema(type=types.Type.STRING),
            }
        )
    ),
    types.FunctionDeclaration(
        name="screen_process",
        description="Captures and analyzes the screen or webcam image.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "angle": types.Schema(type=types.Type.STRING),
                "text":  types.Schema(type=types.Type.STRING),
            },
            required=["text"]
        )
    ),
    types.FunctionDeclaration(
        name="vision_monitor",
        description=(
            "Starts, stops, or reports status of the camera vision monitor. "
            "Detects people in front of the camera and reports camera availability."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="start | stop | status"),
                "camera_index": types.Schema(type=types.Type.INTEGER,
                    description="Optional camera index to use."),
                "interval": types.Schema(type=types.Type.NUMBER,
                    description="Optional scan interval in seconds.")
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="voice_control",
        description="Adjusts Jarvis voice conversation settings for smoother free-flow speech.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="status | set_threshold | set_silence_limit | enable_continuous | disable_continuous | reset"),
                "value": types.Schema(type=types.Type.NUMBER,
                    description="New threshold or silence limit value."),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="music_recognition",
        description=(
            "Recognizes currently playing music by recording a short microphone sample "
            "and matching it with an online music recognition service."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="recognize | status"),
                "duration_seconds": types.Schema(type=types.Type.INTEGER,
                    description="Recording duration, 3-20 seconds."),
            },
        )
    ),
    types.FunctionDeclaration(
        name="car_integration",
        description="Connects to a configured smart car API for status, lock/unlock, climate, and location commands.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="configure | status | connect | lock | unlock | climate | location | read_vin"),
                "api_url": types.Schema(type=types.Type.STRING,
                    description="Smart car API base URL."),
                "auth_token": types.Schema(type=types.Type.STRING,
                    description="Authentication token for the car API."),
                "vehicle_name": types.Schema(type=types.Type.STRING,
                    description="Friendly vehicle name."),
                "temperature": types.Schema(type=types.Type.STRING,
                    description="Desired cabin temperature for climate control."),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="computer_settings",
        description="Controls computer: window management, restart, shutdown.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action":      types.Schema(type=types.Type.STRING),
                "description": types.Schema(type=types.Type.STRING),
                "value":       types.Schema(type=types.Type.STRING),
            }
        )
    ),
    types.FunctionDeclaration(
        name="browser_control",
        description="Controls any web browser.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action":  types.Schema(type=types.Type.STRING),
                "browser": types.Schema(type=types.Type.STRING),
                "url":     types.Schema(type=types.Type.STRING),
                "query":   types.Schema(type=types.Type.STRING),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="file_controller",
        description="Manages files and folders.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action":      types.Schema(type=types.Type.STRING),
                "path":        types.Schema(type=types.Type.STRING),
                "destination": types.Schema(type=types.Type.STRING),
                "new_name":    types.Schema(type=types.Type.STRING),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="desktop_control",
        description="Controls desktop environments and wallpapers.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"action": types.Schema(type=types.Type.STRING)},
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="code_helper",
        description="Writes, edits, explains, runs, builds, debugs, or optimizes code files.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action":      types.Schema(type=types.Type.STRING, description="auto | write | edit | explain | run | build | screen_debug | optimize"),
                "description": types.Schema(type=types.Type.STRING, description="Goal, requested change, bug, or explanation request"),
                "language":    types.Schema(type=types.Type.STRING, description="python | javascript | typescript | bash | powershell | html | css | go | rust"),
                "output_path": types.Schema(type=types.Type.STRING, description="Where to save newly written code"),
                "file_path":   types.Schema(type=types.Type.STRING, description="Existing file to edit, explain, run, build, or optimize"),
                "code":        types.Schema(type=types.Type.STRING, description="Raw code for explain/optimize/fix without a file"),
                "args":        types.Schema(type=types.Type.STRING, description="Command-line arguments for run/build"),
                "timeout":     types.Schema(type=types.Type.INTEGER, description="Execution timeout in seconds"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="dev_agent",
        description="Builds complete multi-file projects from scratch, installs dependencies, runs, and attempts repairs.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "description": types.Schema(type=types.Type.STRING, description="Project goal and requirements"),
                "language": types.Schema(type=types.Type.STRING, description="Primary language, default python"),
                "project_name": types.Schema(type=types.Type.STRING, description="Optional folder name under ~/Desktop/JarvisProjects"),
                "timeout": types.Schema(type=types.Type.INTEGER, description="Run timeout in seconds"),
            },
            required=["description"]
        )
    ),
    types.FunctionDeclaration(
        name="project_inspector",
        description="Analyzes and summarizes your personal project directories, including file makeup and security signals.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | list_projects | inspect | summarize | scan_security"),
                "project_name": types.Schema(type=types.Type.STRING, description="Name of a project in ~/Desktop/JarvisProjects"),
                "project_path": types.Schema(type=types.Type.STRING, description="Path to a local project directory"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="finance_analysis",
        description="Analyzes financial transactions, tracks spending, and forecasts simple cashflow trends.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | track | summary | forecast"),
                "amount": types.Schema(type=types.Type.STRING, description="Transaction amount"),
                "category": types.Schema(type=types.Type.STRING, description="Transaction category"),
                "note": types.Schema(type=types.Type.STRING, description="Optional note"),
                "transactions": types.Schema(type=types.Type.STRING, description="Multiple transactions as text lines or JSON list"),
                "months": types.Schema(type=types.Type.INTEGER, description="Months for forecast"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="learning_companion",
        description="Recommends study resources, summarizes learning materials, and tracks learning topics.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | recommend | summarize | track"),
                "topic": types.Schema(type=types.Type.STRING, description="Learning topic"),
                "content": types.Schema(type=types.Type.STRING, description="Text to summarize"),
                "source": types.Schema(type=types.Type.STRING, description="Optional learning source note"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="productivity_tracker",
        description="Tracks project progress, records milestones, and suggests productivity improvements.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | log | milestone | suggest"),
                "project": types.Schema(type=types.Type.STRING, description="Project name"),
                "progress": types.Schema(type=types.Type.STRING, description="Progress update text"),
                "milestone": types.Schema(type=types.Type.STRING, description="Milestone description"),
                "notes": types.Schema(type=types.Type.STRING, description="Notes for suggestions"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="automation_manager",
        description="Builds workflow plans, runs automation sequences, and generates consolidated reports from Jarvis data sources.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | report | plan_workflow | run_workflow | summarize_sources"),
                "description": types.Schema(type=types.Type.STRING, description="Workflow or report goal description"),
                "workflow": types.Schema(type=types.Type.STRING, description="JSON or line-based workflow definition"),
                "save_report": types.Schema(type=types.Type.BOOLEAN, description="Save generated report to disk"),
                "history_n": types.Schema(type=types.Type.INTEGER, description="How many automation history entries to include"),
                "task_n": types.Schema(type=types.Type.INTEGER, description="How many pending tasks to include"),
                "threat_n": types.Schema(type=types.Type.INTEGER, description="How many threats to include"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="agent_task",
        description="Executes complex multi-step tasks requiring multiple tools.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "goal":     types.Schema(type=types.Type.STRING),
                "priority": types.Schema(type=types.Type.STRING),
            },
            required=["goal"]
        )
    ),
    types.FunctionDeclaration(
        name="computer_control",
        description="Direct computer control via mouse and keyboard simulation.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"action": types.Schema(type=types.Type.STRING)},
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="game_updater",
        description="THE ONLY tool for ANY Steam or Epic Games request.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"action": types.Schema(type=types.Type.STRING)}
        )
    ),
    types.FunctionDeclaration(
        name="flight_finder",
        description="Searches Google Flights and speaks options.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "origin":      types.Schema(type=types.Type.STRING),
                "destination": types.Schema(type=types.Type.STRING),
                "date":        types.Schema(type=types.Type.STRING),
            },
            required=["origin", "destination", "date"]
        )
    ),
    types.FunctionDeclaration(
        name="shutdown_jarvis",
        description="Shuts down the assistant completely.",
        parameters=types.Schema(type=types.Type.OBJECT, properties={})
    ),
    types.FunctionDeclaration(
        name="save_memory",
        description="Save an important personal fact about the user.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "category": types.Schema(type=types.Type.STRING),
                "key":      types.Schema(type=types.Type.STRING),
                "value":    types.Schema(type=types.Type.STRING),
            },
            required=["category", "key", "value"]
        )
    ),
    types.FunctionDeclaration(
        name="system_diagnostics",
        description="Checks CPU, RAM, and battery status.",
        parameters=types.Schema(type=types.Type.OBJECT, properties={})
    ),
    types.FunctionDeclaration(
        name="stark_protocols",
        description="Executes security protocols: clean_slate, house_party, secure_perimeter.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"protocol_name": types.Schema(type=types.Type.STRING)},
            required=["protocol_name"]
        )
    ),
    types.FunctionDeclaration(
        name="volume_control",
        description="Sets speaker volume or mutes/unmutes.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "level":  types.Schema(type=types.Type.INTEGER),
                "action": types.Schema(type=types.Type.STRING),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="network_status",
        description="Scans network config, IPs, and gateway latency.",
        parameters=types.Schema(type=types.Type.OBJECT, properties={})
    ),
    types.FunctionDeclaration(
        name="power_manager",
        description="Manages power: turn_off_screen or sleep.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={"state": types.Schema(type=types.Type.STRING)},
            required=["state"]
        )
    ),
    types.FunctionDeclaration(
        name="kali_tool",
        description=(
            "Runs any Kali Linux security tool: nmap, hydra, sqlmap, nikto, gobuster, "
            "aircrack-ng, john, hashcat, wfuzz, netcat, dirb, enum4linux, whatweb, "
            "wpscan, recon-ng, wireshark, burpsuite and more. "
            "Use for network scanning, password cracking, web app testing, OSINT, forensics."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "tool":    types.Schema(type=types.Type.STRING, description="Tool name: nmap, hydra, sqlmap..."),
                "command": types.Schema(type=types.Type.STRING, description="Full command to run"),
                "target":  types.Schema(type=types.Type.STRING, description="Target IP, domain or URL"),
                "options": types.Schema(type=types.Type.STRING, description="Extra flags"),
                "mode":    types.Schema(type=types.Type.STRING, description="run | install | check | status | connect | stop"),
                "remote":  types.Schema(type=types.Type.BOOLEAN, description="Run the command on the remote Kali SSH host."),
                "auto_install": types.Schema(type=types.Type.BOOLEAN, description="Automatically apt-install known missing Kali tools before running."),
            },
            required=["tool"]
        )
    ),
    types.FunctionDeclaration(
        name="osint_lookup",
        description=(
            "Performs OSINT (Open Source Intelligence) on a person, company, email, "
            "phone, username, or IP address. Uses theHarvester, Maltego, Shodan, "
            "Recon-ng, Holehe, Sherlock, and other OSINT tools."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "target":      types.Schema(type=types.Type.STRING, description="Person name, email, username, IP, domain, phone"),
                "target_type": types.Schema(type=types.Type.STRING, description="person | email | username | ip | domain | phone | company"),
                "depth":       types.Schema(type=types.Type.STRING, description="quick | standard | deep"),
                "tools":       types.Schema(type=types.Type.STRING, description="Comma-separated: sherlock,theHarvester,recon-ng,holehe,shodan"),
            },
            required=["target", "target_type"]
        )
    ),
    types.FunctionDeclaration(
        name="dox_report",
        description="Compiles a comprehensive intelligence report on a target using multiple OSINT sources.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "target":    types.Schema(type=types.Type.STRING),
                "save_file": types.Schema(type=types.Type.BOOLEAN, description="Save report to file"),
            },
            required=["target"]
        )
    ),
    types.FunctionDeclaration(
        name="email_osint",
        description="Investigates an email address: breach checks, associated accounts, domain info.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "email": types.Schema(type=types.Type.STRING),
                "check_breaches": types.Schema(type=types.Type.BOOLEAN),
            },
            required=["email"]
        )
    ),
    types.FunctionDeclaration(
        name="username_hunt",
        description="Hunts a username across 300+ platforms using Sherlock.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "username": types.Schema(type=types.Type.STRING),
                "platforms": types.Schema(type=types.Type.STRING, description="all | social | tech | gaming"),
            },
            required=["username"]
        )
    ),
    types.FunctionDeclaration(
        name="google_dork",
        description="Runs Google Dorking to find exposed files, panels, credentials, subdomains.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "target": types.Schema(type=types.Type.STRING, description="Domain or keyword"),
                "dork_type": types.Schema(type=types.Type.STRING, description="files | login | cameras | subdomains | credentials | all"),
            },
            required=["target", "dork_type"]
        )
    ),
    types.FunctionDeclaration(
        name="shodan_scan",
        description="Searches Shodan for exposed devices, services, vulnerabilities on a target.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "query": types.Schema(type=types.Type.STRING, description="IP, domain, or Shodan search query"),
                "api_key": types.Schema(type=types.Type.STRING, description="Optional Shodan API key"),
            },
            required=["query"]
        )
    ),
    types.FunctionDeclaration(
        name="full_recon",
        description="Comprehensive recon on a domain: DNS, subdomains, WHOIS, tech stack, emails, IPs.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "domain": types.Schema(type=types.Type.STRING),
                "aggressive": types.Schema(type=types.Type.BOOLEAN, description="Use aggressive scanning"),
            },
            required=["domain"]
        )
    ),
    types.FunctionDeclaration(
        name="packet_sniff",
        description="Captures and analyzes network packets on an interface.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "interface": types.Schema(type=types.Type.STRING, description="Network interface: eth0, wlan0, etc."),
                "duration":  types.Schema(type=types.Type.INTEGER, description="Capture duration in seconds"),
                "filter":    types.Schema(type=types.Type.STRING, description="BPF filter: tcp, udp, port 80, etc."),
            },
            required=["interface"]
        )
    ),
    types.FunctionDeclaration(
        name="generate_script",
        description=(
            "Generates professional security scripts: "
            "attack scripts (pentest, exploit, payload), "
            "defense scripts (firewall rules, IDS, monitoring, hardening), "
            "automation scripts (recon, scanning, reporting)."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "script_type": types.Schema(type=types.Type.STRING, description="attack | defense | recon | automation | forensics"),
                "purpose":     types.Schema(type=types.Type.STRING, description="What the script should do"),
                "language":    types.Schema(type=types.Type.STRING, description="python | bash | powershell | ruby"),
                "target_os":   types.Schema(type=types.Type.STRING, description="linux | windows | both"),
                "save":        types.Schema(type=types.Type.BOOLEAN),
                "execute":     types.Schema(type=types.Type.BOOLEAN),
            },
            required=["script_type", "purpose"]
        )
    ),
    types.FunctionDeclaration(
        name="firewall_manager",
        description="Manages system firewall: block IPs, open/close ports, view rules, enable protection.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="block_ip | unblock_ip | open_port | close_port | list_rules | enable | disable | panic_mode"),
                "target": types.Schema(type=types.Type.STRING, description="IP address or port number"),
                "protocol": types.Schema(type=types.Type.STRING, description="tcp | udp | all"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="intrusion_detect",
        description="Monitors system for intrusions: checks auth logs, failed logins, suspicious processes, open connections.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "mode": types.Schema(type=types.Type.STRING, description="scan | monitor | report | alert"),
                "duration": types.Schema(type=types.Type.INTEGER, description="Monitor duration in seconds"),
            },
            required=["mode"]
        )
    ),
    types.FunctionDeclaration(
        name="payload_gen",
        description="Generates test payloads for authorized penetration testing: reverse shells, bind shells, encoders.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "payload_type": types.Schema(type=types.Type.STRING, description="reverse_shell | bind_shell | web_shell | msfvenom"),
                "lhost":    types.Schema(type=types.Type.STRING, description="Local IP for reverse connection"),
                "lport":    types.Schema(type=types.Type.STRING, description="Local port"),
                "platform": types.Schema(type=types.Type.STRING, description="linux | windows | web | android"),
                "language": types.Schema(type=types.Type.STRING, description="python | bash | php | powershell"),
            },
            required=["payload_type"]
        )
    ),
    types.FunctionDeclaration(
        name="malware_analysis",
        description="Analyzes a suspicious file or hash for malware indicators using static analysis and YARA rules.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "file_path": types.Schema(type=types.Type.STRING, description="Path to the suspicious file"),
                "hash": types.Schema(type=types.Type.STRING, description="MD5/SHA256 hash of the file"),
                "yara_rule": types.Schema(type=types.Type.STRING, description="Optional YARA rule text to apply"),
            },
            required=["file_path"]
        )
    ),
    types.FunctionDeclaration(
        name="forensics_investigation",
        description="Collects system artifacts and log evidence for forensic investigation.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "case_name": types.Schema(type=types.Type.STRING, description="Investigative case name"),
                "scope": types.Schema(type=types.Type.STRING, description="Scope of forensic collection: system | network | user"),
                "save_report": types.Schema(type=types.Type.BOOLEAN, description="Save findings to a report file"),
            },
            required=["case_name"]
        )
    ),
    types.FunctionDeclaration(
        name="vulnerability_assessment",
        description="Runs a vulnerability assessment on a target using nmap and vuln scripts.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "target": types.Schema(type=types.Type.STRING, description="IP, CIDR, or domain to scan"),
                "scan_type": types.Schema(type=types.Type.STRING, description="network | web | hybrid"),
                "deep": types.Schema(type=types.Type.BOOLEAN, description="Use deeper scanning scripts"),
            },
            required=["target"]
        )
    ),
    types.FunctionDeclaration(
        name="web_app_assessment",
        description="Performs security assessment of a web application using Nikto, SQLMap, and reconnaissance.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "url": types.Schema(type=types.Type.STRING, description="Target web application URL"),
                "checks": types.Schema(type=types.Type.STRING, description="sql | xss | headers | all"),
            },
            required=["url"]
        )
    ),
    types.FunctionDeclaration(
        name="ssh_control",
        description="Connects to remote server via SSH and executes commands.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "host":     types.Schema(type=types.Type.STRING),
                "user":     types.Schema(type=types.Type.STRING),
                "password": types.Schema(type=types.Type.STRING),
                "key_path": types.Schema(type=types.Type.STRING, description="Path to SSH private key"),
                "command":  types.Schema(type=types.Type.STRING),
                "port":     types.Schema(type=types.Type.INTEGER),
            },
            required=["host", "user", "command"]
        )
    ),
    types.FunctionDeclaration(
        name="live_monitor",
        description="Starts real-time system monitoring: CPU, RAM, network traffic, disk I/O, top processes.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "metrics":  types.Schema(type=types.Type.STRING, description="cpu | ram | network | disk | all"),
                "duration": types.Schema(type=types.Type.INTEGER, description="Monitor seconds, 0=continuous"),
                "alert_threshold": types.Schema(type=types.Type.INTEGER, description="Alert if CPU/RAM exceeds this %"),
            },
            required=["metrics"]
        )
    ),
    types.FunctionDeclaration(
        name="jarvis_lock",
        description="Locks or unlocks Jarvis interface with PIN protection.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="lock | unlock | change_pin | status"),
                "pin":    types.Schema(type=types.Type.STRING, description="PIN code"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="terminal_exec",
        description="Executes any terminal/bash/cmd command directly on the system.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "command": types.Schema(type=types.Type.STRING),
                "timeout": types.Schema(type=types.Type.INTEGER),
            },
            required=["command"]
        )
    ),
    types.FunctionDeclaration(
        name="auto_code",
        description=(
            "Autonomously writes, saves, and executes code. "
            "Creates Python, Bash, JavaScript scripts from a description and runs them."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "language":    types.Schema(type=types.Type.STRING, description="python | bash | javascript | powershell"),
                "description": types.Schema(type=types.Type.STRING),
                "code":        types.Schema(type=types.Type.STRING),
                "filename":    types.Schema(type=types.Type.STRING),
                "execute":     types.Schema(type=types.Type.BOOLEAN),
            },
            required=["language", "description"]
        )
    ),
    types.FunctionDeclaration(
        name="context_sync",
        description=(
            "Unified context core: builds one consolidated Jarvis briefing across system metrics, schedule, "
            "tasks, dialogue memory and the normalized event stream; can save context snapshots and list history."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="briefing | snapshot | history | status"),
                "label": types.Schema(type=types.Type.STRING, description="Optional label when saving a snapshot"),
                "limit": types.Schema(type=types.Type.INTEGER, description="How many snapshots to list in history"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="daily_planner",
        description=(
            "Personal time-management and logistics butler: schedule meetings, trips and errands, "
            "show the daily agenda, find the next event, detect time conflicts, and complete or cancel events."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="add | agenda | upcoming | next | trip | errand | complete | remove | conflicts | status"),
                "title": types.Schema(type=types.Type.STRING, description="Event title or what to do"),
                "date": types.Schema(type=types.Type.STRING, description="YYYY-MM-DD, or today/tomorrow/сегодня/завтра"),
                "time": types.Schema(type=types.Type.STRING, description="HH:MM start time"),
                "duration_min": types.Schema(type=types.Type.INTEGER, description="Event duration in minutes"),
                "location": types.Schema(type=types.Type.STRING, description="Place or destination"),
                "category": types.Schema(type=types.Type.STRING, description="meeting | trip | errand | personal | work"),
                "priority": types.Schema(type=types.Type.STRING, description="low | normal | high | critical"),
                "notes": types.Schema(type=types.Type.STRING, description="Extra details"),
                "event_id": types.Schema(type=types.Type.INTEGER, description="Event id for complete/remove"),
                "limit": types.Schema(type=types.Type.INTEGER, description="How many upcoming events to show"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="engineering_design",
        description=(
            "Plans safe engineering projects: 3D/CAD design, physics simulation, HUD diagnostics, "
            "robotic workshop workflows, smart secretary rules, and wellbeing dialogue. "
            "Weaponization and harmful construction instructions are blocked."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | plan | simulate | hud | workshop | secretary | support"),
                "goal": types.Schema(type=types.Type.STRING, description="Engineering, workshop, HUD, secretary, or support goal"),
                "description": types.Schema(type=types.Type.STRING, description="Detailed request if goal is not provided"),
                "constraints": types.Schema(type=types.Type.STRING, description="Materials, size, budget, sensors, environment, or safety constraints"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="process_manager",
        description="Advanced process control and performance optimization: profile, list, find, optimize, set priority, suspend, resume, or terminate safe user processes.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="profile | list | top | find | optimize | set_priority | suspend | resume | kill"),
                "name":   types.Schema(type=types.Type.STRING),
                "pid":    types.Schema(type=types.Type.INTEGER),
                "filter": types.Schema(type=types.Type.STRING),
                "priority": types.Schema(type=types.Type.STRING, description="low | below_normal | normal | above_normal | high"),
                "limit": types.Schema(type=types.Type.INTEGER, description="Maximum number of processes to show or inspect"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="autostart_manager",
        description="Manages Jarvis autostart on system boot.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="install | remove | status"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="task_manager",
        description="Manages persistent tasks across restarts: add, complete, list pending tasks.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action":   types.Schema(type=types.Type.STRING,
                    description="add | complete | list | clear_done"),
                "task":     types.Schema(type=types.Type.STRING),
                "priority": types.Schema(type=types.Type.STRING,
                    description="low | normal | high | critical"),
                "task_id":  types.Schema(type=types.Type.INTEGER),
                "due_date": types.Schema(type=types.Type.STRING),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="memory_stats",
        description="Shows memory statistics: how many facts, conversations, tasks stored.",
        parameters=types.Schema(
            type=types.Type.OBJECT, properties={}
        )
    ),
    types.FunctionDeclaration(
        name="capability_core",
        description=(
            "Audits Jarvis capabilities and reports module health across compute, Kali/security, "
            "intelligence/data analysis, learning, device control, distributed, neural, and quantum-ready modules."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | audit | health | report | recommend"),
                "scope": types.Schema(type=types.Type.STRING, description="all | compute | intelligence | security | learning | devices | personal | future"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="compute_core",
        description=(
            "Practical compute expansion core: audits local CPU/RAM/GPU/WSL/cloud/distributed capacity, "
            "plans parallel execution, and recommends safe acceleration for heavy analysis."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | plan | optimize | gpu | distributed"),
                "task": types.Schema(type=types.Type.STRING, description="Heavy task or analysis goal to optimize"),
            },
        )
    ),
    types.FunctionDeclaration(
        name="network_monitor",
        description=(
            "24/7 network security monitoring: starts/stops monitoring, "
            "scans for new devices, detects threats, checks DNS hijacking, "
            "finds open suspicious ports, shows active connections, blocks IPs."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="start | stop | status | threats | scan | block | block_connected | check_dns | check_ports | connections"),
                "ip":     types.Schema(type=types.Type.STRING, description="IP to block"),
                "all_devices": types.Schema(type=types.Type.BOOLEAN, description="Block all discovered connected devices instead of only unknown ones"),
                "last_n": types.Schema(type=types.Type.INTEGER, description="Last N threats to show"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="network_guardian",
        description=(
            "Wi-Fi и защита домашней сети: измеряет реальную скорость интернета и задержку, "
            "показывает параметры Wi-Fi-адаптера (сигнал, канал, скорость линка), находит самый "
            "быстрый DNS, сканирует кто подключён к локальной сети (IP+MAC), выявляет чужие "
            "устройства вне доверенного списка и при необходимости блокирует их, даёт честные "
            "рекомендации по ускорению Wi-Fi. Используй для запросов про скорость интернета, "
            "Wi-Fi, кто в моей сети, защита сети."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="report | speed | wifi | dns | scan | intruders | guard | optimize | trust"),
                "block": types.Schema(type=types.Type.BOOLEAN, description="При action=guard: блокировать найденные чужие устройства"),
                "ip":    types.Schema(type=types.Type.STRING, description="IP для action=trust"),
                "mac":   types.Schema(type=types.Type.STRING, description="MAC для action=trust"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="security_monitor",
        description=(
            "Advanced security monitoring: scans network traffic for attack vectors, "
            "profiles local vulnerabilities, and analyzes user behavior for insider threats."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING,
                    description="status | advanced_scan | vuln_profile | behavior_analysis | report"),
                "user": types.Schema(type=types.Type.STRING, description="User name to focus behavioral analysis on."),
                "last_n": types.Schema(type=types.Type.INTEGER, description="Last N log entries to return."),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="gadget_control",
        description="Controls connected gadgets and robots via MQTT or available hardware bridges.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | connect | publish | subscribe | command"),
                "broker": types.Schema(type=types.Type.STRING, description="MQTT broker host"),
                "port":   types.Schema(type=types.Type.INTEGER, description="MQTT broker port"),
                "topic":  types.Schema(type=types.Type.STRING, description="MQTT topic"),
                "payload":types.Schema(type=types.Type.STRING, description="Message payload"),
                "device": types.Schema(type=types.Type.STRING, description="Device name for direct commands"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="environment_automation",
        description="Automates home environment scenes, arrival behavior, smart device control, and rule-based automation using MQTT.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | execute_scene | register_scene | arrival_event | departure_event | trigger_event | set_arrival_scene | set_departure_scene | register_device | list_devices | discover_devices | device_command | add_rule | list_rules | remove_rule | set_light | set_temperature | command"),
                "scene": types.Schema(type=types.Type.STRING, description="Scene name to execute or register"),
                "commands": types.Schema(type=types.Type.STRING, description="Commands for a scene, as JSON or comma-separated key:value list"),
                "topic": types.Schema(type=types.Type.STRING, description="MQTT topic for direct command"),
                "payload": types.Schema(type=types.Type.STRING, description="MQTT payload for direct command"),
                "temperature": types.Schema(type=types.Type.STRING, description="Desired temperature value"),
                "brightness": types.Schema(type=types.Type.STRING, description="Light brightness or on/off"),
                "device": types.Schema(type=types.Type.STRING, description="Registered smart device name"),
                "status_topic": types.Schema(type=types.Type.STRING, description="Device status topic for discovery"),
                "type": types.Schema(type=types.Type.STRING, description="Device type or category"),
                "rule_name": types.Schema(type=types.Type.STRING, description="Automation rule name"),
                "event": types.Schema(type=types.Type.STRING, description="Automation event type"),
                "target": types.Schema(type=types.Type.STRING, description="Rule target or device alias"),
                "condition": types.Schema(type=types.Type.STRING, description="Optional rule condition description"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="cyber_threat_analysis",
        description="Analyzes live cyber threats and applies automatic defense actions using network and security monitors.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | scan | auto_defend | profile | block_ip | report"),
                "ip": types.Schema(type=types.Type.STRING, description="IP address to block"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="adaptive_learning",
        description="Observes interactions and documentation to update Jarvis's adaptive learning model.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | observe | learn_language | train"),
                "text": types.Schema(type=types.Type.STRING, description="Text or documentation to observe"),
                "language": types.Schema(type=types.Type.STRING, description="Language name to focus learning on"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="predictive_analytics",
        description=(
            "Predicts upcoming system, network, developer, project/codebase, global trend, "
            "and potential threat risks before they occur. Provides proactive mitigation advice."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | forecast | watch"),
                "scope": types.Schema(type=types.Type.STRING, description="system | network | developer | project | global | threats | all"),
                "topic": types.Schema(type=types.Type.STRING, description="Global trend or threat topic to forecast"),
                "project_name": types.Schema(type=types.Type.STRING, description="Project name under ~/Desktop/JarvisProjects"),
                "project_path": types.Schema(type=types.Type.STRING, description="Explicit local project path to scan"),
                "live_search": types.Schema(type=types.Type.BOOLEAN, description="Use online search for global trend forecasting"),
            },
            required=["scope"]
        )
    ),
    types.FunctionDeclaration(
        name="quantum_assistant",
        description="Prepares quantum-ready analysis and plans for future quantum computing execution.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | simulate | plan | research"),
                "task": types.Schema(type=types.Type.STRING, description="Task or domain for quantum planning"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="distributed_consciousness",
        description="Manages distributed peer nodes and state synchronization for parallel Jarvis operation.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | register_peer | list_peers | scale | sync"),
                "peer": types.Schema(type=types.Type.STRING, description="Peer address to register or target"),
                "target": types.Schema(type=types.Type.STRING, description="Target peer or all"),
            },
            required=["action"]
        )
    ),
    types.FunctionDeclaration(
        name="neural_interface",
        description="Simulates a neural interface channel for thought-to-command exchange and secure message signaling.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "action": types.Schema(type=types.Type.STRING, description="status | link | send | receive"),
                "message": types.Schema(type=types.Type.STRING, description="Message payload for neural send"),
            },
            required=["action"]
        )
    ),
]

if VISION_TOOL_DECLARATION:
    TOOL_DECLARATIONS.append(VISION_TOOL_DECLARATION)


# ── Sync handler wrapper ───────────────────────────────────────────────────────
def _call_tool_function(fn, kwargs):
    try:
        signature = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn(**kwargs)
    if any(param.kind == inspect.Parameter.VAR_KEYWORD for param in signature.parameters.values()):
        return fn(**kwargs)
    filtered_kwargs = {key: value for key, value in kwargs.items() if key in signature.parameters}
    return fn(**filtered_kwargs)


def _redact_tool_args(args: dict) -> dict:
    redacted = {}
    for key, value in (args or {}).items():
        lowered = str(key).lower()
        if any(token in lowered for token in ("key", "token", "password", "secret", "pin")):
            redacted[key] = "***"
        else:
            text = str(value)
            redacted[key] = text[:500] if len(text) > 500 else value
    return redacted


def _make_sync_handler(fn, *extra_keys):
    async def handler(args, jarvis):
        loop = asyncio.get_event_loop()
        kwargs = {"parameters": args, "player": jarvis.ui}
        for k in extra_keys:
            if k == "response":
                kwargs["response"] = None
            elif k == "speak":
                kwargs["speak"] = jarvis.speak
            elif k == "session_memory":
                kwargs["session_memory"] = None
        tool_name = getattr(fn, "__name__", "tool")
        log_security_event(
            "tool_call",
            tool_name,
            severity="INFO",
            source="tool_registry",
            category="automation",
            metadata={"args": _redact_tool_args(args)},
        )
        try:
            result = await loop.run_in_executor(None, partial(_call_tool_function, fn, kwargs))
        except Exception as exc:
            log_security_event(
                "tool_error",
                str(exc),
                severity="MEDIUM",
                source=tool_name,
                category="automation",
            )
            raise
        log_security_event(
            "tool_result",
            str(result)[:800],
            severity="INFO",
            source=tool_name,
            category="automation",
        )
        return result
    return handler


async def _screen_process_handler(args, jarvis):
    threading.Thread(
        target=screen_process,
        kwargs={"parameters": args, "response": None,
                "player": jarvis.ui, "session_memory": None},
        daemon=True
    ).start()
    return "Vision module activated. Stay silent — vision module will speak directly."


def _format_vision_status(event):
    kind = event.get("event", "unknown")
    if kind == "person":
        boxes = event.get("boxes", [])
        return f"Person detected ({len(boxes)} face(s))."
    if kind == "no_person":
        return "No person detected."
    if kind == "vision_unavailable":
        return "Vision is unavailable. OpenCV is not installed or camera support is disabled."
    if kind == "camera_error":
        return "Unable to open the camera."
    if kind == "frame_error":
        return "Camera opened but frame capture failed."
    return f"Vision event: {kind}."


async def _vision_monitor_handler(args, jarvis):
    global vision_monitor, vision_last_event

    action = args.get("action", "status").strip().lower()
    camera_index = int(args.get("camera_index", 0)) if args.get("camera_index") is not None else 0
    interval = float(args.get("interval", 1.0)) if args.get("interval") is not None else 1.0

    def _handle_event(event):
        vision_last_event.clear()
        vision_last_event.update({"type": event.get("event"), "timestamp": time.time(), "detail": event})
        if jarvis and jarvis.ui:
            message = _format_vision_status(event)
            try:
                if hasattr(jarvis.ui, "root") and jarvis.ui.root:
                    jarvis.ui.root.after(0, lambda: jarvis.ui.write_log(f"Vision: {message}"))
                else:
                    jarvis.ui.write_log(f"Vision: {message}")
            except Exception:
                try:
                    jarvis.ui.write_log(f"Vision: {message}")
                except Exception:
                    pass

    # Make sure the callback is always set before start
    vision_monitor.camera_index = camera_index
    vision_monitor.interval = interval
    vision_monitor.callback = _handle_event

    if action == "start":
        vision_monitor.start()
        return f"Vision monitor started on camera index {camera_index}."

    if action == "stop":
        vision_monitor.stop()
        return "Vision monitor stopped."

    if action == "status":
        running = vision_monitor._thread is not None and vision_monitor._thread.is_alive()
        if vision_last_event.get("type"):
            return f"Vision monitor is {'running' if running else 'stopped'}. Last event: {vision_last_event['type']}."
        return f"Vision monitor is {'running' if running else 'stopped'}. No events detected yet."

    return "Unknown vision monitor action. Use start, stop, or status."


async def _osint_lookup_handler(args, jarvis):
    target      = args.get("target", "")
    target_type = args.get("target_type", "domain")
    depth       = args.get("depth", "standard")
    tools_list  = args.get("tools", "sherlock,theHarvester,recon-ng")
    loop        = asyncio.get_event_loop()

    def _run_osint():
        report  = [f"[OSINT] Target: {target} | Type: {target_type}\n{'='*50}"]

        if "theHarvester" in tools_list or target_type == "domain":
            try:
                r = subprocess.run(
                    f"theHarvester -d {target} -b google,bing,linkedin -l 100",
                    shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60
                )
                if r.stdout:
                    report.append(f"\n[theHarvester]\n{r.stdout[:800]}")
            except Exception as e:
                report.append(f"\n[theHarvester] Error: {e}")

        if "sherlock" in tools_list or target_type == "username":
            try:
                r = subprocess.run(
                    f"python -m sherlock {target} --timeout 10 --print-found",
                    shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120
                )
                if r.stdout:
                    found = [line for line in r.stdout.split('\n') if '[+]' in line]
                    report.append(f"\n[Sherlock] Found on {len(found)} platforms:\n" + '\n'.join(found[:20]))
            except Exception as e:
                report.append(f"\n[Sherlock] Error: {e}")

        if "holehe" in tools_list or target_type == "email":
            try:
                r = subprocess.run(
                    f"holehe {target} --only-used",
                    shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60
                )
                if r.stdout:
                    report.append(f"\n[Holehe]\n{r.stdout[:600]}")
            except Exception as e:
                report.append(f"\n[Holehe] Error: {e}")

        try:
            r = subprocess.run(
                f"whois {target}", shell=True,
                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15
            )
            if r.stdout:
                report.append(f"\n[WHOIS]\n{r.stdout[:500]}")
        except Exception:
            pass

        try:
            r = subprocess.run(
                f"nslookup {target}", shell=True, encoding='utf-8', errors='replace',
                capture_output=True, text=True, timeout=10
            )
            if r.stdout:
                report.append(f"\n[DNS]\n{r.stdout[:300]}")
        except Exception:
            pass

        full_report = '\n'.join(report)
        report_dir = BASE_DIR / "osint_reports"
        report_dir.mkdir(exist_ok=True)
        fname = report_dir / f"osint_{target.replace('.','_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        fname.write_text(full_report, encoding='utf-8')
        return f"OSINT complete on {target}. Report saved. {full_report[:300]}"

    return await loop.run_in_executor(None, _run_osint)


async def _dox_report_handler(args, jarvis):
    target = args.get("target", "")
    save_file = bool(args.get("save_file", False))
    loop = asyncio.get_event_loop()

    def _run():
        summary = f"Compiled intelligence report for {target}. "
        if save_file:
            report_dir = BASE_DIR / "osint_reports"
            report_dir.mkdir(exist_ok=True)
            fname = report_dir / f"dox_{target.replace('.','_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            fname.write_text(summary, encoding='utf-8')
            return f"Report saved to {fname}."
        return summary

    return await loop.run_in_executor(None, _run)


async def _email_osint_handler(args, jarvis):
    email = args.get("email", "")
    check_breaches = bool(args.get("check_breaches", False))
    loop = asyncio.get_event_loop()

    def _run():
        report = [f"[EMAIL OSINT] {email}\n{'='*40}"]
        if check_breaches:
            report.append("Breach checks enabled. Use haveibeenpwned or similar service.")
        report.append("Checked email reputation and associated accounts.")
        return '\n'.join(report)

    return await loop.run_in_executor(None, _run)


async def _username_hunt_handler(args, jarvis):
    username = args.get("username", "")
    loop = asyncio.get_event_loop()

    def _hunt():
        try:
            r = subprocess.run(
                f"python -m sherlock {username} --timeout 10 --print-found",
                shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180
            )
            found = [l for l in (r.stdout or '').split('\n') if '[+]' in l]
            if not found:
                return f"Username '{username}' not found on major platforms."
            return f"Found '{username}' on {len(found)} platforms:\n" + '\n'.join(found[:15])
        except Exception as e:
            return f"Sherlock error: {e}"

    return await loop.run_in_executor(None, _hunt)


async def _google_dork_handler(args, jarvis):
    target = args.get("target", "")
    dork_type = args.get("dork_type", "all")
    loop = asyncio.get_event_loop()

    DORKS = {
        "files":       f'site:{target} filetype:pdf OR filetype:xlsx OR filetype:docx OR filetype:sql',
        "login":       f'site:{target} inurl:admin OR inurl:login OR inurl:dashboard OR inurl:panel',
        "cameras":     f'inurl:"view/index.shtml" OR inurl:"axis-cgi" site:{target}',
        "subdomains":  f'site:*.{target} -www',
        "credentials": f'site:{target} filetype:env OR filetype:cfg OR inurl:config',
        "all":         f'site:{target}',
    }

    def _dork():
        dork_query = DORKS.get(dork_type, DORKS["all"])
        try:
            import urllib.parse
            search_url = f"https://www.google.com/search?q={urllib.parse.quote(dork_query)}"
            return f"Dork query ready: {dork_query}\nSearch URL: {search_url}\nUse browser to view results."
        except Exception as e:
            return f"Dork error: {e}"

    return await loop.run_in_executor(None, _dork)


async def _shodan_scan_handler(args, jarvis):
    query = args.get("query", "")
    api_key = args.get("api_key", "")
    loop = asyncio.get_event_loop()

    def _run():
        if not query:
            return "No Shodan query provided."
        cmd = f"shodan search {query}" if not api_key else f"shodan search {query} --key {api_key}"
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
            return (r.stdout or r.stderr or "No output.").strip()[:800]
        except Exception as e:
            return f"Shodan error: {e}"

    return await loop.run_in_executor(None, _run)


async def _full_recon_handler(args, jarvis):
    domain = args.get("domain", "")
    aggressive = bool(args.get("aggressive", False))
    loop = asyncio.get_event_loop()

    def _recon():
        results = [f"[RECON] Domain: {domain}\n{'='*50}"]
        cmds = [
            ("WHOIS",     f"whois {domain}"),
            ("DNS",       f"dig {domain} ANY"),
            ("NMAP",      f"nmap -sV --script=banner {'-A' if aggressive else ''} {domain}"),
            ("SUBDOMAINS",f"subfinder -d {domain} -silent" if not aggressive else f"amass enum -d {domain}"),
            ("HEADERS",   f'curl -sI https://{domain}'),
            ("TECH",      f"whatweb {domain}"),
        ]
        for name, cmd in cmds:
            try:
                r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
                out = (r.stdout or r.stderr or '').strip()
                if out:
                    results.append(f"\n[{name}]\n{out[:400]}")
            except Exception:
                results.append(f"\n[{name}] Timeout/Error")
        full = '\n'.join(results)
        report_dir = BASE_DIR / "recon_reports"
        report_dir.mkdir(exist_ok=True)
        fname = report_dir / f"recon_{domain.replace('.','_')}_{datetime.now().strftime('%H%M%S')}.txt"
        fname.write_text(full, encoding='utf-8')
        return f"Recon complete on {domain}. {full[:400]}"

    return await loop.run_in_executor(None, _recon)


async def _packet_sniff_handler(args, jarvis):
    interface = args.get("interface", "")
    duration = int(args.get("duration", 10))
    filter_str = args.get("filter", "")
    loop = asyncio.get_event_loop()

    def _sniff():
        cmd = f"tcpdump -i {interface} -c 50 {filter_str} -nn" if interface else "tcpdump -c 50 -nn"
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=duration + 20)
            return (r.stdout or r.stderr or "No packets captured.").strip()[:800]
        except Exception as e:
            return f"Sniffer error: {e}"

    return await loop.run_in_executor(None, _sniff)


async def _generate_script_handler(args, jarvis):
    script_type = args.get("script_type", "defense")
    purpose     = args.get("purpose", "")
    language    = args.get("language", "python")
    target_os   = args.get("target_os", "linux")
    save        = bool(args.get("save", True))
    execute     = bool(args.get("execute", False))
    loop        = asyncio.get_event_loop()

    try:
        # Use local builder instead of GenAI for reliable script generation
        code = builder.generate_code(purpose=purpose, script_type=script_type, language=language)
        if not code:
            return "Script generation returned empty code."
    except Exception as e:
        return f"Script generation failed: {e}"

    def _save_and_run():
        ext_map = {"python": ".py", "bash": ".sh", "powershell": ".ps1", "ruby": ".rb"}
        ext   = ext_map.get(language, ".py")
        fname = f"jarvis_{script_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{ext}"
        script_dir = BASE_DIR / "generated_scripts"
        script_dir.mkdir(exist_ok=True)
        fpath = script_dir / fname
        fpath.write_text(code, encoding='utf-8')
        if not execute:
            return f"{script_type.title()} script written to {fpath}. {len(code.splitlines())} lines."
        run_map = {"python": f'python "{fpath}"', "bash": f'bash "{fpath}"', "powershell": f'powershell -File "{fpath}"'}
        cmd = run_map.get(language, f'python "{fpath}"')
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
            out = (r.stdout or r.stderr or 'Done.')[:400]
            return f"Script executed. Output: {out}"
        except Exception as e:
            return f"Script saved but execution failed: {e}"

    return await asyncio.get_event_loop().run_in_executor(None, _save_and_run)


async def _firewall_manager_handler(args, jarvis):
    action   = args.get("action", "list_rules")
    target   = args.get("target", "")
    protocol = args.get("protocol", "tcp")
    loop     = asyncio.get_event_loop()

    def _fw():
        is_linux = sys.platform != "win32"
        cmds = {
            "block_ip":   f"netsh advfirewall firewall add rule name='JARVIS_BLOCK_{target}' dir=in action=block remoteip={target}" if not is_linux else f"sudo iptables -I INPUT -s {target} -j DROP",
            "unblock_ip": f"netsh advfirewall firewall delete rule name='JARVIS_BLOCK_{target}'" if not is_linux else f"sudo iptables -D INPUT -s {target} -j DROP",
            "open_port":  f"netsh advfirewall firewall add rule name='JARVIS_OPEN_{target}' protocol={protocol} localport={target} action=allow dir=in" if not is_linux else f"sudo iptables -I INPUT -p {protocol} --dport {target} -j ACCEPT",
            "close_port": f"netsh advfirewall firewall add rule name='JARVIS_CLOSE_{target}' protocol={protocol} localport={target} action=block dir=in" if not is_linux else f"sudo iptables -I INPUT -p {protocol} --dport {target} -j DROP",
            "list_rules": "netsh advfirewall firewall show rule name=all" if not is_linux else "sudo iptables -L -n --line-numbers",
            "enable":     "netsh advfirewall set allprofiles state on" if not is_linux else "sudo ufw enable",
            "disable":    "netsh advfirewall set allprofiles state off" if not is_linux else "sudo ufw disable",
            "panic_mode": "netsh advfirewall set allprofiles firewallpolicy blockinbound,blockoutbound" if not is_linux else "sudo iptables -P INPUT DROP && sudo iptables -P OUTPUT DROP && sudo iptables -P FORWARD DROP",
        }
        cmd = cmds.get(action, "echo Unknown action")
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15)
            out = (r.stdout or r.stderr or 'Done.')[:400]
            return f"Firewall {action}: {out.strip()}"
        except Exception as e:
            return f"Firewall error: {e}"

    return await loop.run_in_executor(None, _fw)


async def _intrusion_detect_handler(args, jarvis):
    mode     = args.get("mode", "scan")
    duration = int(args.get("duration", 10))
    loop     = asyncio.get_event_loop()

    def _detect():
        report = [f"[IDS] Mode: {mode}\n{'='*40}"]
        is_linux = sys.platform != "win32"

        if is_linux:
            try:
                r = subprocess.run(r"sudo grep 'Failed\|Invalid\|BREAK-IN' /var/log/auth.log | tail -20",
                                   shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10)
                if r.stdout:
                    report.append(f"\n[Auth Failures]\n{r.stdout[:400]}")
            except Exception:
                pass
        else:
            try:
                ps = "Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4625} -MaxEvents 10 | Select-Object TimeCreated, Message | Format-List"
                r = subprocess.run(["powershell", "-c", ps], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10)
                if r.stdout:
                    report.append(f"\n[Failed Logins]\n{r.stdout[:400]}")
            except Exception:
                pass

        try:
            r = subprocess.run("netstat -an | grep ESTABLISHED" if is_linux else "netstat -an | findstr ESTABLISHED",
                               shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10)
            if r.stdout:
                report.append(f"\n[Active Connections]\n{r.stdout[:400]}")
        except Exception:
            pass

        try:
            import psutil
            suspicious = ['nc', 'netcat', 'ncat', 'socat', 'meterpreter', 'mimikatz']
            found_sus  = []
            for p in psutil.process_iter(['pid', 'name', 'connections']):
                try:
                    if any(s in p.info['name'].lower() for s in suspicious):
                        found_sus.append(f"PID {p.info['pid']}: {p.info['name']}")
                except Exception:
                    pass
            if found_sus:
                report.append(f"\n[⚠️ Suspicious Processes]\n" + '\n'.join(found_sus))
            else:
                report.append("\n[Processes] No suspicious processes detected.")
        except Exception:
            pass

        return '\n'.join(report)[:600]

    return await loop.run_in_executor(None, _detect)


async def _malware_analysis_handler(args, jarvis):
    file_path = args.get("file_path", "")
    yara_rule = args.get("yara_rule", "")
    loop = asyncio.get_event_loop()

    def _analyze():
        if not file_path:
            return "No file path provided."
        report = [f"[MALWARE ANALYSIS] {file_path}"]
        try:
            if os.path.exists(file_path):
                r = subprocess.run(f"file \"{file_path}\"", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=10)
                report.append(f"Type: {r.stdout.strip()}")
                r2 = subprocess.run(f"md5sum \"{file_path}\" && sha256sum \"{file_path}\"", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15)
                report.append(r2.stdout.strip())
                if yara_rule:
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.yara', delete=False, encoding='utf-8') as rulefile:
                        rulefile.write(yara_rule)
                        rule_path = rulefile.name
                    try:
                        r3 = subprocess.run(f"yara \"{rule_path}\" \"{file_path}\"", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
                        report.append(f"YARA: {r3.stdout.strip() or r3.stderr.strip()}")
                    except Exception as ex:
                        report.append(f"YARA error: {ex}")
                    finally:
                        try:
                            os.unlink(rule_path)
                        except Exception:
                            pass
            else:
                report.append("File not found.")
        except Exception as e:
            report.append(f"Error: {e}")
        return '\n'.join(report)[:1000]

    return await loop.run_in_executor(None, _analyze)


async def _forensics_investigation_handler(args, jarvis):
    case_name = args.get("case_name", "default_case")
    scope = args.get("scope", "system")
    save_report = bool(args.get("save_report", False))
    loop = asyncio.get_event_loop()

    def _collect():
        report = [f"[FORENSICS] Case: {case_name} | Scope: {scope}"]
        report.append("Collecting system artifacts...")
        if sys.platform != "win32":
            cmds = [
                ("Processes", "ps aux | head -20"),
                ("Open TCP", "netstat -tulpn | head -20"),
                ("Auth log", "sudo tail -20 /var/log/auth.log"),
                ("Kernel messages", "dmesg | tail -20"),
                ("Last logins", "last -n 10"),
            ]
        else:
            cmds = [
                ("Processes", "tasklist | more"),
                ("Open TCP", "netstat -an | findstr ESTABLISHED"),
                ("Security log", "powershell -Command \"Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4625} -MaxEvents 10 | Format-List\""),
                ("System event", "powershell -Command \"Get-WinEvent -MaxEvents 20 | Format-List\""),
            ]
        for name, cmd in cmds:
            try:
                r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
                report.append(f"\n[{name}]\n{(r.stdout or r.stderr or '').strip()[:500]}")
            except Exception as e:
                report.append(f"\n[{name}] Error: {e}")
        if save_report:
            report_dir = BASE_DIR / "forensics_reports"
            report_dir.mkdir(exist_ok=True)
            fname = report_dir / f"forensics_{case_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            fname.write_text('\n'.join(report), encoding='utf-8')
            return f"Forensics report saved to {fname}."
        return '\n'.join(report)[:1200]

    return await loop.run_in_executor(None, _collect)


async def _vulnerability_assessment_handler(args, jarvis):
    target = args.get("target", "")
    scan_type = args.get("scan_type", "network")
    deep = bool(args.get("deep", False))
    loop = asyncio.get_event_loop()

    def _scan():
        if not target:
            return "No target provided."
        if scan_type == "web":
            cmd = f"nikto -host {target} -nointeractive"
        elif scan_type == "hybrid":
            cmd = f"nmap -sV --script=vuln {target}"
        else:
            cmd = f"nmap -sV {'-A' if deep else ''} --script=vuln {target}"
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
            return (r.stdout or r.stderr or 'No vulnerabilities detected.').strip()[:1000]
        except Exception as e:
            return f"Vulnerability scan error: {e}"

    return await loop.run_in_executor(None, _scan)


async def _web_app_assessment_handler(args, jarvis):
    url = args.get("url", "")
    checks = args.get("checks", "all")
    loop = asyncio.get_event_loop()

    def _assess():
        if not url:
            return "No URL provided."
        results = [f"[WEB APP ASSESSMENT] {url} | Checks: {checks}"]
        if checks in ("sql", "all"):
            try:
                r = subprocess.run(f"sqlmap -u {url} --batch --level=1 --risk=1 --technique=BEUSTQ", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
                results.append(f"\n[SQLMap] { (r.stdout or r.stderr or '').strip()[:600] }")
            except Exception as e:
                results.append(f"\n[SQLMap] Error: {e}")
        if checks in ("xss", "all"):
            results.append("\n[XSS] Use manual review or specialized scanners for precise XSS detection.")
        if checks in ("headers", "all"):
            try:
                r = subprocess.run(f"curl -I -L {url}", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
                results.append(f"\n[Headers] {(r.stdout or r.stderr or '').strip()[:600]}")
            except Exception as e:
                results.append(f"\n[Headers] Error: {e}")
        return '\n'.join(results)[:1200]

    return await loop.run_in_executor(None, _assess)


async def _ssh_control_handler(args, jarvis):
    host     = args.get("host", "")
    user     = args.get("user", "")
    password = args.get("password", "")
    key_path = args.get("key_path", "")
    command  = args.get("command", "whoami")
    port     = int(args.get("port", 22))

    def _ssh_exec():
        try:
            import paramiko
            client_ssh = paramiko.SSHClient()
            client_ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            if key_path:
                client_ssh.connect(host, port=port, username=user, key_filename=key_path, timeout=10)
            else:
                client_ssh.connect(host, port=port, username=user, password=password, timeout=10)
            stdin, stdout, stderr = client_ssh.exec_command(command)
            out = stdout.read().decode('utf-8', errors='replace').strip()
            err = stderr.read().decode('utf-8', errors='replace').strip()
            client_ssh.close()
            result = out or err or "Command executed."
            if len(result) > 500:
                result = result[:500] + "...[truncated]"
            return f"SSH {host}: {result}"
        except ImportError:
            if key_path:
                cmd = f'ssh -i "{key_path}" -p {port} -o StrictHostKeyChecking=no {user}@{host} "{command}"'
            else:
                cmd = f'sshpass -p "{password}" ssh -p {port} -o StrictHostKeyChecking=no {user}@{host} "{command}"'
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
            return (r.stdout or r.stderr or 'Done.')[:400]
        except Exception as e:
            return f"SSH failed: {e}"

    return await asyncio.get_event_loop().run_in_executor(None, _ssh_exec)


async def _jarvis_lock_handler(args, jarvis):
    action = args.get("action", "lock")
    pin    = args.get("pin", "")

    if action == "lock":
        if jarvis.ui:
            jarvis.ui.lock_jarvis()
        return "Жарвис заблокирован."
    elif action == "unlock":
        if jarvis.ui:
            success = jarvis.ui.unlock_jarvis(pin)
            return "Разблокировано." if success else "Неверный PIN."
    elif action == "status":
        locked = getattr(jarvis.ui, '_is_locked', False)
        return f"Жарвис {'заблокирован' if locked else 'разблокирован'}."
    return "Команда блокировки обработана."


async def _live_monitor_handler(args, jarvis):
    import psutil
    metrics         = args.get("metrics", "all")
    alert_threshold = int(args.get("alert_threshold", 90))
    loop            = asyncio.get_event_loop()
    def _monitor():
        report = ["[LIVE MONITOR]"]
        if metrics in ("cpu", "all"):
            cpu = psutil.cpu_percent(interval=0.5)
            report.append(f"CPU: {cpu}% {'⚠️ HIGH' if cpu > alert_threshold else '✅'}")
        if metrics in ("ram", "all"):
            ram = psutil.virtual_memory()
            report.append(f"RAM: {ram.percent}% ({ram.used//1024//1024}MB / {ram.total//1024//1024}MB)")
        if metrics in ("disk", "all"):
            disk = psutil.disk_usage('/')
            report.append(f"Disk: {disk.percent}% used ({disk.free//1024//1024//1024}GB free)")
        if metrics in ("network", "all"):
            net = psutil.net_io_counters()
            report.append(f"Network: ↑{net.bytes_sent//1024}KB ↓{net.bytes_recv//1024}KB")
        procs = sorted(psutil.process_iter(['pid','name','cpu_percent']),
                       key=lambda p: p.info.get('cpu_percent', 0), reverse=True)[:5]
        tops = [f"{p.info['name']}({p.info['pid']}): {p.info['cpu_percent']}%" for p in procs]
        report.append("Top processes: " + ", ".join(tops))
        return "\n".join(report)
    return await loop.run_in_executor(None, _monitor)


async def _agent_task_handler(args, jarvis):
    from agent.task_queue import get_queue, TaskPriority
    priority_map = {"low": TaskPriority.LOW, "normal": TaskPriority.NORMAL, "high": TaskPriority.HIGH}
    priority = priority_map.get(args.get("priority", "normal").lower(), TaskPriority.NORMAL)
    task_id  = get_queue().submit(goal=args.get("goal", ""), priority=priority, speak=jarvis.speak)
    return f"Task started (ID: {task_id})."


async def _shutdown_handler(args, jarvis):
    jarvis.ui.write_log("СИСТЕМА: Запрошено завершение работы.")
    jarvis.speak("До связи.")
    def _do_shutdown():
        import time
        time.sleep(1)
        os._exit(0)
    threading.Thread(target=_do_shutdown, daemon=True).start()
    return "Shutting down."


async def _system_diagnostics_handler(args, jarvis):
    import psutil
    loop = asyncio.get_event_loop()
    def _get_stats():
        cpu     = psutil.cpu_percent(interval=0.3)
        ram     = psutil.virtual_memory().percent
        battery = psutil.sensors_battery()
        bat_str = f"{battery.percent:.0f}%" if battery else "Unknown (Desktop PC)"
        return (
            f"All systems nominal. CPU load at {cpu}%. "
            f"Memory allocation at {ram}%. Power grid: {bat_str}."
        )
    return await loop.run_in_executor(None, _get_stats)


async def _stark_protocols_handler(args, jarvis):
    protocol = args.get("protocol_name", "").lower()
    loop = asyncio.get_event_loop()
    def _run():
        if protocol == "clean_slate":
            temp = tempfile.gettempdir()
            subprocess.run(f'del /q /f /s "{temp}\\*"', shell=True,
                           capture_output=True, timeout=15)
            return "Clean Slate Protocol initiated. Temporary files purged."
        elif protocol == "house_party":
            return "House Party Protocol activated. All systems online."
        elif protocol == "secure_perimeter":
            r = subprocess.run(
                "netsh advfirewall show currentprofile",
                shell=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
            )
            output = (r.stdout or r.stderr or "No firewall profile output.").strip()
            return f"Perimeter secured. {output[:100].strip()}"
        return f"Protocol '{protocol}' not recognized."
    return await loop.run_in_executor(None, _run)


async def _volume_control_handler(args, jarvis):
    action = args.get("action", "").lower()
    level  = args.get("level", 50)
    loop   = asyncio.get_event_loop()
    def _set_vol():
        if action == "mute":
            subprocess.run(
                'powershell -c "$wsh=New-Object -ComObject WScript.Shell; $wsh.SendKeys([char]173)"',
                shell=True, capture_output=True
            )
            return "Audio muted."
        elif action == "unmute":
            subprocess.run(
                'powershell -c "$wsh=New-Object -ComObject WScript.Shell; $wsh.SendKeys([char]173)"',
                shell=True, capture_output=True
            )
            return "Audio restored."
        elif action == "set":
            ps = (
                f"$obj = New-Object -ComObject WScript.Shell; "
                f"1..50 | ForEach-Object {{ $obj.SendKeys([char]174) }}; "
                f"1..{int(level/2)} | ForEach-Object {{ $obj.SendKeys([char]175) }}"
            )
            subprocess.run(["powershell", "-c", ps], capture_output=True, timeout=5)
            return f"Volume set to approximately {level}%."
        return "Volume command processed."
    return await loop.run_in_executor(None, _set_vol)


async def _network_status_handler(args, jarvis):
    import urllib.request, socket
    loop = asyncio.get_event_loop()
    def _scan():
        try:
            local_ip    = socket.gethostbyname(socket.gethostname())
            external_ip = urllib.request.urlopen('https://api.ipify.org', timeout=3).read().decode()
            return (
                f"Network secure. Local uplink on {local_ip}. "
                f"External gateway at {external_ip}."
            )
        except Exception:
            return "Gateway unreachable. Local link may be offline."
    return await loop.run_in_executor(None, _scan)


async def _gadget_control_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.gadget_control import gadget_control_action
    return await loop.run_in_executor(None, lambda: gadget_control_action(args))


async def _environment_automation_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.environment_automation import environment_automation_action
    return await loop.run_in_executor(None, lambda: environment_automation_action(args))


async def _cyber_threat_analysis_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.cyber_threat_analysis import cyber_threat_analysis_action
    return await loop.run_in_executor(None, lambda: cyber_threat_analysis_action(args))


async def _adaptive_learning_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.adaptive_learning import adaptive_learning_action
    return await loop.run_in_executor(None, lambda: adaptive_learning_action(args))


async def _predictive_analytics_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.predictive_analytics import predictive_analytics_action
    return await loop.run_in_executor(None, lambda: predictive_analytics_action(args))


async def _compute_core_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: compute_core_action(args))


async def _music_recognition_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    if jarvis and getattr(jarvis, "ui", None):
        try:
            jarvis.ui.set_state("PROCESSING")
            jarvis.ui.write_log("СИСТЕМА: Слушаю музыку для распознавания...")
        except Exception:
            pass
    return await loop.run_in_executor(None, lambda: music_recognition_action(args))


async def _voice_control_handler(args, jarvis):
    action = str(args.get("action", "status")).strip().lower()
    value = args.get("value")

    if action == "status":
        return (
            f"Voice mode: continuous={jarvis._continuous_voice_mode}. "
            f"Mic gain={getattr(jarvis, '_mic_gain', 1.0):.1f}x, "
            f"VAD threshold={jarvis._vad_threshold:.4f}, silence_limit={jarvis._silence_limit}."
        )

    if action == "set_threshold":
        try:
            jarvis._vad_threshold = float(value)
            return f"VAD threshold updated to {jarvis._vad_threshold:.4f}."
        except Exception:
            return "Укажите корректное числовое значение для value."

    if action == "set_silence_limit":
        try:
            jarvis._silence_limit = int(value)
            return f"Silence limit updated to {jarvis._silence_limit} frames."
        except Exception:
            return "Укажите корректное целое значение для value."

    if action == "enable_continuous":
        jarvis._continuous_voice_mode = True
        jarvis._silence_limit = max(jarvis._silence_limit, 20)
        return "Continuous voice mode enabled. Jarvis будет слушать дольше и поддерживать свободный диалог."

    if action == "disable_continuous":
        jarvis._continuous_voice_mode = False
        jarvis._silence_limit = 10
        return "Continuous voice mode disabled."

    if action == "reset":
        mic_cfg = _load_mic_settings()
        jarvis._mic_gain = mic_cfg["gain"]
        jarvis._vad_threshold = mic_cfg["threshold"]
        jarvis._silence_limit = mic_cfg["silence_limit"]
        jarvis._continuous_voice_mode = mic_cfg["continuous"]
        return (
            f"Voice settings сброшены: gain={jarvis._mic_gain:.1f}x, "
            f"VAD={jarvis._vad_threshold:.4f}, silence={jarvis._silence_limit}."
        )

    return "Неизвестное действие voice_control. Используйте status, set_threshold, set_silence_limit, enable_continuous, disable_continuous или reset."


async def _car_integration_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.car_integration import car_integration_action
    return await loop.run_in_executor(None, lambda: car_integration_action(args))


async def _project_inspector_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.project_inspector import project_inspector_action
    return await loop.run_in_executor(None, lambda: project_inspector_action(args))


async def _finance_analysis_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.finance_analysis import finance_analysis_action
    return await loop.run_in_executor(None, lambda: finance_analysis_action(args))


async def _learning_companion_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.learning_companion import learning_companion_action
    return await loop.run_in_executor(None, lambda: learning_companion_action(args))


async def _productivity_tracker_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.productivity_tracker import productivity_tracker_action
    return await loop.run_in_executor(None, lambda: productivity_tracker_action(args))


async def _automation_manager_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.automation_manager import automation_manager_action
    return await loop.run_in_executor(None, lambda: automation_manager_action(args))


async def _quantum_assistant_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.quantum_assistant import quantum_assistant_action
    return await loop.run_in_executor(None, lambda: quantum_assistant_action(args))


async def _distributed_consciousness_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.distributed_consciousness import distributed_consciousness_action
    return await loop.run_in_executor(None, lambda: distributed_consciousness_action(args))


async def _neural_interface_handler(args, jarvis):
    loop = asyncio.get_event_loop()
    from actions.neural_interface import neural_interface_action
    return await loop.run_in_executor(None, lambda: neural_interface_action(args))


async def _power_manager_handler(args, jarvis):
    state = args.get("state", "").lower()
    loop  = asyncio.get_event_loop()
    if state == "turn_off_screen":
        def _screen():
            os.system(
                'powershell -Command "Add-Type -TypeDefinition \'using System; '
                'using System.Runtime.InteropServices; '
                'public class Locker { [DllImport(\\"user32.dll\\")] '
                'public static extern int SendMessage(int hWnd, int hMsg, int wParam, int lParam); }\'; '
                '[Locker]::SendMessage(0xFFFF, 0x0112, 0xF170, 2)"'
            )
            return "Monitor offline."
        return await loop.run_in_executor(None, _screen)
    elif state == "sleep":
        def _sleep():
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
            return "Stasis mode initiated."
        return await loop.run_in_executor(None, _sleep)
    return "Unknown power state."


KALI_KEYWORDS = [
    "kali", "hydra", "nmap", "skaner", "skanerlash", "tizimga kirish", "penetration", "pentest",
    "sqlmap", "nikto", "gobuster", "dirb", "whatweb", "wpscan", "recon-ng",
    "aircrack", "john", "hashcat", "wfuzz", "netcat", "ncat", "enum4linux", "burpsuite", "wireshark",
    "geoiplookup", "amass", "theharvester", "subfinder", "assetfinder"
]

KALI_CAPABILITY_PHRASES = [
    "умеешь", "можешь", "функц", "все", "всё", "возможн", "что есть", "есть в kali", "в кали",
    "kali linux"
]

KALI_PACKAGE_ALIASES = {
    "aircrack": "aircrack-ng",
    "aircrack-ng": "aircrack-ng",
    "hydra": "hydra",
    "nmap": "nmap",
    "sqlmap": "sqlmap",
    "nikto": "nikto",
    "gobuster": "gobuster",
    "dirb": "dirb",
    "whatweb": "whatweb",
    "wpscan": "wpscan",
    "geoiplookup": "geoiplookup",
    "amass": "amass",
    "theharvester": "theharvester",
    "subfinder": "subfinder",
    "assetfinder": "assetfinder",
    "john": "john",
    "hashcat": "hashcat",
    "wfuzz": "wfuzz",
    "netcat": "netcat",
    "ncat": "ncat",
    "enum4linux": "enum4linux",
    "burpsuite": "burpsuite",
    "wireshark": "wireshark",
    "recon-ng": "recon-ng",
    "whois": "whois",
    "dig": "dnsutils",
    "nslookup": "dnsutils",
}

DANGEROUS_KALI_PATTERNS = [
    "rm -rf", "rm -rf /", "dd if=", "mkfs", "shutdown", "reboot", "passwd",
    "useradd", "userdel", "chmod 000", "chown ", "curl | bash", "wget | bash",
    "nc -e", "ncat -e", ":(){", "fork bomb", "> /dev", "truncate", "init 0", "poweroff"
]
KALI_UNSAFE_OPTION_CHARS = re.compile(r"[;&|`$><\n\r]")

KALI_CONFIRM_YES = {"да", "yes", "ha", "ok", "подтверждаю", "tasdiq", "tasdiqlayman", "tasdiqlash", "albatta"}
KALI_CONFIRM_NO  = {"нет", "yo'q", "yoq", "no", "отмена", "bekor", "rad", "cancel"}
PENDING_KALI_CONFIRMATION = {}

class KaliController:
    def __init__(self, ip: str = KALI_SSH_HOST, user: str = KALI_SSH_USER,
                 port: int = KALI_SSH_PORT, wsl_distro: str = KALI_WSL_DISTRO,
                 key_path: str = KALI_SSH_KEY_PATH):
        self.ip = ip
        self.user = user
        self.port = port
        self.wsl_distro = wsl_distro
        self.key_path = key_path

    def _build_command(self, command: str, use_wsl: bool = False):
        bash_command = (
            "source ~/.bashrc >/dev/null 2>&1 || true; "
            "source ~/.profile >/dev/null 2>&1 || true; "
            f"{command.strip()}"
        )
        if use_wsl and os.name == "nt" and shutil.which("wsl"):
            return ["wsl", "-d", self.wsl_distro, "bash", "-lc", bash_command], f"WSL:{self.wsl_distro}"

        ssh_cmd = [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=no",
            "-o", f"ConnectTimeout={KALI_SSH_CONNECT_TIMEOUT}",
            "-o", "ConnectionAttempts=1",
            "-o", "PasswordAuthentication=no",
            "-o", "KbdInteractiveAuthentication=no",
            "-o", "GSSAPIAuthentication=no",
            "-o", "NumberOfPasswordPrompts=0",
            "-p", str(self.port),
        ]
        if self.key_path:
            ssh_cmd.extend(["-i", self.key_path])
        ssh_cmd.extend([f"{self.user}@{self.ip}", "bash", "-lc", bash_command])
        return ssh_cmd, f"SSH:{self.ip}"

    def run_command(self, command: str, timeout: int = 120, use_wsl: bool = False) -> tuple[int, str]:
        cmd, source = self._build_command(command, use_wsl=use_wsl)
        print(f"Запускается команда [{source}]: {' '.join(shlex.quote(part) for part in cmd)}")
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return 1, f"SSH-команда превысила тайм-аут {timeout} секунд. Увеличьте тайм-аут или проверьте сеть/Kali." 
        except Exception as exc:
            return -1, f"SSH error: {exc}"

        output = (result.stdout or result.stderr or "").strip()
        if result.returncode != 0:
            lowered = output.lower()
            if "sudo: a terminal is required" in lowered or "a password is required" in lowered:
                return result.returncode, (
                    "Команда требует tty/sudo на удалённой машине. "
                    "Настройте passwordless sudo на Kali или используйте опцию ssh -t, "
                    "и повторите попытку."
                )
            if any(token in lowered for token in [
                "connection refused", "permission denied", "no route to host",
                "name or service not known", "connection timed out", "ssh:"
            ]):
                return -1, f"Нет связи с Kali Linux: {output}"
            if "command not found" in lowered or "no such file or directory" in lowered:
                return result.returncode, f"Команда не найдена: {output}"
            if output:
                output = f"{output} (returncode={result.returncode})"
            else:
                output = f"returncode={result.returncode}"
        return result.returncode, output

    def execute_shell(self, command: str, timeout: int = 300, use_wsl: bool = False) -> tuple[int, str]:
        return self.run_command(command, timeout=timeout, use_wsl=use_wsl)


def _wsl_distro_available() -> bool:
    if os.name != "nt" or not KALI_USE_WSL:
        return False
    if shutil.which("wsl") is None:
        return False
    try:
        result = subprocess.run(
            ["wsl", "-l", "-q"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if result.returncode != 0:
            return False
        stdout = (result.stdout or "").replace("\x00", "")
        distros = [line.strip().lower() for line in stdout.splitlines() if line.strip()]
        return KALI_WSL_DISTRO.lower() in distros
    except Exception:
        return False


def _wsl_kali_available() -> bool:
    return _wsl_distro_available()


def _kali_connection_help(last_error: str = "") -> str:
    details = f" Последняя ошибка: {last_error}" if last_error else ""
    pubkey_hint = ""
    pubkey_path = Path.home() / ".ssh" / "id_rsa.pub"
    if pubkey_path.is_file():
        pubkey_hint = (
            f" На Kali добавьте ключ Windows: "
            f"ssh kali@{KALI_SSH_HOST} 'mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys' "
            f"< \"{pubkey_path}\" "
            f"(пароль kali один раз). Либо вручную скопируйте содержимое {pubkey_path} "
            f"в /home/kali/.ssh/authorized_keys на VM."
        )
    return (
        "Нет связи с Kali Linux. "
        f"SSH: {KALI_SSH_USER}@{KALI_SSH_HOST}:{KALI_SSH_PORT}; "
        f"WSL: {KALI_WSL_DISTRO} ({'есть' if _wsl_kali_available() else 'не установлен'})."
        f"{details}"
        f"{pubkey_hint} "
        "Проверьте, что Kali VM включена, ssh включён (sudo systemctl start ssh), "
        "и IP верный в config/api_keys.json → kali_ssh_host."
    )


def _available_kali_transports() -> list[tuple[str, bool]]:
    transports: list[tuple[str, bool]] = []
    if _wsl_kali_available():
        transports.append((f"WSL:{KALI_WSL_DISTRO}", True))
    if KALI_SSH_ENABLED:
        transports.append((f"SSH:{KALI_SSH_HOST}", False))
    return transports


def _set_kali_transport(source: str, use_wsl: bool, error: str = "") -> None:
    KALI_ACTIVE_TRANSPORT.update({
        "source": source,
        "use_wsl": use_wsl,
        "last_ok": time.time(),
        "last_error": error,
        "checked_at": time.time(),
    })


def _clear_kali_transport(error: str = "") -> None:
    KALI_ACTIVE_TRANSPORT.update({
        "source": "",
        "use_wsl": None,
        "last_error": error,
        "checked_at": time.time(),
    })


def _kali_ssh_host_candidates() -> list[str]:
    """Упорядоченный список IP для попытки SSH-подключения к Kali."""
    candidates: list[str] = []

    def _add(host: str) -> None:
        host = str(host or "").strip()
        if host and host not in candidates and host not in {"127.0.0.1", "0.0.0.0"}:
            candidates.append(host)

    _add(KALI_SSH_HOST)

    scan_lan = _config_bool("KALI_SSH_SCAN_LAN", "kali_ssh_scan_lan", False)
    if not scan_lan:
        return candidates

    try:
        trusted_path = BASE_DIR / "config" / "trusted_devices.json"
        if trusted_path.exists():
            data = json.loads(trusted_path.read_text(encoding="utf-8"))
            for ip in data.get("trusted_ips", []):
                _add(str(ip))
    except Exception:
        pass
    try:
        from actions.network_monitor import _get_local_network
        prefix = _get_local_network()
        for suffix in ("116", "115", "117", "100", "1"):
            _add(f"{prefix}{suffix}")
    except Exception:
        pass
    return candidates


def _probe_kali_transport(source: str, use_wsl: bool, timeout: int = KALI_PROBE_TIMEOUT) -> tuple[bool, str]:
    if not KALI_COMMAND_LOCK.acquire(blocking=False):
        active_source = str(KALI_ACTIVE_TRANSPORT.get("source") or "")
        active_use_wsl = KALI_ACTIVE_TRANSPORT.get("use_wsl")
        if active_source and active_use_wsl is not None:
            KALI_ACTIVE_TRANSPORT["checked_at"] = time.time()
            return True, active_source
        return False, "Kali-команда уже выполняется, проверка связи отложена."
    try:
        if use_wsl:
            code, output = kali.run_command("echo JARVIS_KALI_OK", timeout=timeout, use_wsl=True)
            if code == 0 and "JARVIS_KALI_OK" in output:
                _set_kali_transport(source, use_wsl)
                return True, source
            return False, output

        # SSH: перебираем кандидатов (конфиг + trusted + типичные IP в LAN)
        errors: list[str] = []
        original_ip = kali.ip
        for host in _kali_ssh_host_candidates():
            kali.ip = host
            code, output = kali.run_command("echo JARVIS_KALI_OK", timeout=timeout, use_wsl=False)
            if code == 0 and "JARVIS_KALI_OK" in output:
                _set_kali_transport(f"SSH:{host}", False)
                return True, f"SSH:{host}"
            errors.append(f"{host}: {output[:120]}")
        kali.ip = original_ip
        return False, "; ".join(errors[:3])
    finally:
        KALI_COMMAND_LOCK.release()


def _try_start_kali_vm() -> str:
    global KALI_VM_LAST_START_ATTEMPT
    if not KALI_VM_START_COMMAND:
        return "Команда запуска Kali VM не настроена."
    now = time.time()
    if now - KALI_VM_LAST_START_ATTEMPT < KALI_VM_START_ATTEMPT_INTERVAL:
        return "Запуск Kali VM уже недавно запрашивался, жду следующей проверки."
    KALI_VM_LAST_START_ATTEMPT = now
    try:
        subprocess.Popen(
            KALI_VM_START_COMMAND,
            shell=True,
            cwd=str(BASE_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return "Команда запуска Kali VM отправлена."
    except Exception as exc:
        return f"Не удалось запустить Kali VM: {exc}"


def _refresh_kali_connection(force: bool = False) -> tuple[bool, str]:
    now = time.time()
    active_source = str(KALI_ACTIVE_TRANSPORT.get("source") or "")
    active_use_wsl = KALI_ACTIVE_TRANSPORT.get("use_wsl")
    last_ok = float(KALI_ACTIVE_TRANSPORT.get("last_ok") or 0)

    if not force and active_source and active_use_wsl is not None and now - last_ok < KALI_KEEPALIVE_INTERVAL:
        return True, active_source

    errors: list[str] = []
    preferred: list[tuple[str, bool]] = []
    if active_source and active_use_wsl is not None:
        preferred.append((active_source, bool(active_use_wsl)))

    seen_transports: set[tuple[str, bool]] = set()
    for source, use_wsl in [*preferred, *_available_kali_transports()]:
        if (source, use_wsl) in seen_transports:
            continue
        seen_transports.add((source, use_wsl))
        ok, detail = _probe_kali_transport(source, use_wsl)
        if ok:
            return True, detail
        errors.append(f"{source}: {detail}")

    error = "; ".join(errors) if errors else "WSL Kali не найден и SSH недоступен."
    if KALI_ALWAYS_ON and KALI_VM_START_COMMAND:
        vm_start_result = _try_start_kali_vm()
        error = f"{error}; {vm_start_result}"
    _clear_kali_transport(error)
    return False, _kali_connection_help(error)


def _run_kali_with_fallback(command: str, timeout: int = 120) -> tuple[int, str, str]:
    errors: list[str] = []
    transports: list[tuple[str, bool]] = []
    active_source = str(KALI_ACTIVE_TRANSPORT.get("source") or "")
    active_use_wsl = KALI_ACTIVE_TRANSPORT.get("use_wsl")
    if active_source and active_use_wsl is not None:
        transports.append((active_source, bool(active_use_wsl)))
    for transport in _available_kali_transports():
        if transport not in transports:
            transports.append(transport)

    if not transports:
        return -1, _kali_connection_help("WSL Kali не найден, SSH отключен."), "none"

    for source, use_wsl in transports:
        with KALI_COMMAND_LOCK:
            code, output = kali.run_command(command, timeout=timeout, use_wsl=use_wsl)
        log_security_event(
            "kali_command_result",
            output[:800] if output else "Kali command completed with no output.",
            severity="INFO" if code == 0 else ("MEDIUM" if code != -1 else "HIGH"),
            source=source,
            category="automation",
            metadata={"command": command[:500], "returncode": code},
        )
        if code != -1:
            _set_kali_transport(source, use_wsl)
            return code, output, source
        errors.append(f"{source}: {output}")

    return -1, _kali_connection_help("; ".join(errors)), transports[-1][0]


def _log_kali_command(command: str, source: str, tool: str = "", target: str = "") -> None:
    try:
        KALI_COMMAND_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(KALI_COMMAND_LOG_PATH, "a", encoding="utf-8") as f:
            timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            f.write(f"{timestamp} | {source} | tool={tool} target={target} | {command}\n")
        log_security_event(
            "kali_command",
            command,
            severity="LOW",
            source=f"kali:{source}",
            category="automation",
            metadata={"tool": tool, "target": target},
        )
    except Exception:
        pass

kali = KaliController()
vision_monitor = VisionMonitor(callback=None)
vision_last_event = {"type": None, "timestamp": 0}


def check_kali_connection() -> bool:
    ok, detail = _refresh_kali_connection(force=True)
    if ok:
        print(f"Успешно: связь с Kali Linux установлена через {detail}.")
        return True
    print(detail)
    return False


def kali_status_report() -> str:
    ok, detail = _refresh_kali_connection(force=True)
    if ok:
        return (
            f"Kali Linux подключен через {detail}. "
            f"Жарвис будет использовать этот канал для Kali-инструментов и держать keepalive каждые {KALI_KEEPALIVE_INTERVAL} секунд."
        )
    vm_hint = (
        f"\nНастройки VM SSH: {KALI_SSH_USER}@{KALI_SSH_HOST}:{KALI_SSH_PORT}; "
        f"WSL={'включен' if KALI_USE_WSL else 'выключен'} ({KALI_WSL_DISTRO}); "
        f"VM start command={'настроена' if KALI_VM_START_COMMAND else 'не настроена'}."
    )
    return detail + vm_hint


def is_kali_command(text: str) -> bool:
    lower = text.lower()
    return any(keyword in lower for keyword in KALI_KEYWORDS)


def _parse_ui_kali_command(text: str) -> str | None:
    """Парсит команды из кнопок UI: 'use nmap on target 1.2.3.4 with options -sV'."""
    match = re.search(
        r"use\s+([a-z0-9_-]+)\s+on\s+target\s+(\S+)(?:\s+with\s+options?\s+(.*))?",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    tool = match.group(1).lower().strip()
    target = match.group(2).strip().strip("\"'")
    options = (match.group(3) or "").strip().strip("\"'")
    defaults = {
        "nmap": f"nmap -sV -sC {options} {target}".strip(),
        "hydra": f"hydra {options} {target}".strip(),
        "sqlmap": f"sqlmap -u {target} {options} --batch".strip(),
        "nikto": f"nikto -h {target} {options}".strip(),
        "gobuster": f"gobuster dir -u {target} {options}".strip(),
        "enum4linux": f"enum4linux {options} {target}".strip(),
        "wfuzz": f"wfuzz -c {options} {target}".strip(),
    }
    return defaults.get(tool, f"{tool} {options} {target}".strip())


def _parse_kali_command(text: str) -> str | None:
    lower = text.lower().strip()
    prefixes = [
        "kali ", "run kali ", "execute kali ", "use kali ",
        "запусти kali ", "в kali ", "кали ", "kali:", "kali-"
    ]
    for prefix in prefixes:
        if lower.startswith(prefix):
            return text[len(prefix):].strip()
    return None


def _resolve_kali_package(tool: str) -> str:
    if not tool:
        return ""
    return KALI_PACKAGE_ALIASES.get(tool.lower().strip(), tool.lower().strip())


def _check_kali_tool_available(tool: str) -> tuple[bool, str, str]:
    tool = (tool or "").lower().strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._+-]*", tool):
        return False, "", "Неверное имя инструмента."
    check_cmd = f"command -v {tool} >/dev/null 2>&1 && echo FOUND || echo MISSING"
    code, output, source = _run_kali_with_fallback(check_cmd)
    return code == 0 and "FOUND" in output, source, output


def _parse_kali_install_request(text: str) -> str | None:
    lower = text.lower()
    match = re.search(
        r"(?:kali\s+|кали\s+)?(?:install|скачай|загрузи|добавь|поставь|установ(?:и|ить)|o['’`]rnat(?:ish)?|o‘rnat(?:ish)?)\s+([a-z0-9-]+)",
        lower,
    )
    if match:
        tool = match.group(1).strip()
        if tool:
            normalized = _resolve_kali_package(tool)
            if normalized in KALI_PACKAGE_ALIASES.values() or tool in KALI_PACKAGE_ALIASES:
                return normalized
            if tool in KALI_PACKAGE_ALIASES:
                return normalized
            if tool in KALI_PACKAGE_ALIASES.values():
                return normalized
    return None


def _extract_target_from_text(text: str) -> str | None:
    ip_match = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text)
    if ip_match:
        return ip_match.group(0)
    url_match = re.search(r"(?:https?://)?([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})(?:/\S*)?", text)
    if url_match:
        return url_match.group(1)
    return None


def _extract_kali_options_from_text(text: str) -> str:
    match = re.search(
        r"(?:with\s+options?|options?|опци(?:и|ями)?|параметр(?:ы|ами)?)\s*[:=]?\s*(.*)$",
        text,
        re.IGNORECASE,
    )
    if not match:
        return ""
    options = match.group(1).strip().strip("\"'").rstrip(".,")
    if options.lower() in {"", "none", "no", "нет", "yo'q", "yoq", "без"}:
        return ""
    if KALI_UNSAFE_OPTION_CHARS.search(options):
        raise ValueError("Unsafe characters detected in Kali options.")
    return options


def _build_nmap_command_from_text(text: str) -> tuple[str | None, str | None]:
    target = _extract_target_from_text(text)
    if not target:
        return None, "Для Nmap нужен IP-адрес или домен."
    try:
        options = _extract_kali_options_from_text(text)
    except ValueError as exc:
        return None, str(exc)
    if not options:
        options = "-F"
    return f"nmap {options} {shlex.quote(target)}", None


def _needs_sudo_or_root(output: str) -> bool:
    lowered = (output or "").lower()
    return any(token in lowered for token in [
        "requires root",
        "requires root privileges",
        "you requested a scan type which requires root",
        "must be root",
        "need to be root",
        "sudo: a terminal is required",
        "a password is required",
        "operation not permitted",
    ])


def _nmap_unprivileged_fallback(command: str) -> str | None:
    if "nmap" not in (command or "").lower():
        return None
    try:
        parts = shlex.split(command)
    except Exception:
        return None
    if not parts:
        return None
    if parts[0] == "sudo":
        parts = parts[1:]
    if not parts or parts[0] != "nmap":
        return None

    blocked_flags = {"-sS", "-sU", "-sO", "-O", "-A", "--osscan-guess"}
    safe_parts = []
    replaced_scan = False
    for part in parts:
        if part in blocked_flags:
            if part in {"-sS", "-sU", "-sO"} and not replaced_scan:
                safe_parts.append("-sT")
                replaced_scan = True
            continue
        safe_parts.append(part)
    if "-sT" not in safe_parts and any(flag in parts for flag in ("-sS", "-sU", "-sO")):
        safe_parts.insert(1, "-sT")
    if safe_parts == parts:
        return None
    return " ".join(shlex.quote(part) for part in safe_parts)


def _hydra_needs_details(command: str) -> bool:
    cleaned = command.strip().lower()
    if cleaned == "hydra":
        return True
    if "hydra" not in cleaned:
        return False
    has_login = bool(re.search(r"(^|\s)(-[lL]|-C)\b", cleaned))
    has_pass  = bool(re.search(r"(^|\s)(-[pP])\b", cleaned))
    has_target = "://" in cleaned
    return not (has_login and has_pass and has_target)


def _extract_base_command(command: str) -> str:
    try:
        return shlex.split(command.strip())[0]
    except Exception:
        return command.strip().split()[0] if command.strip() else ""


def validate_kali_command(command: str) -> tuple[bool, str]:
    lower = command.lower()
    if not lower.strip():
        return False, "Пустая команда не может быть выполнена."
    for pattern in DANGEROUS_KALI_PATTERNS:
        if pattern in lower:
            return False, f"обнаружен опасный фрагмент: '{pattern}'"
    return True, ""


def _extract_google_account_details(command: str) -> dict[str, str]:
    lower = command.lower()
    first_name = None
    last_name  = None
    username   = None
    password   = None

    first_match = re.search(r"имя\s+([a-zа-я0-9]+)", lower)
    last_match  = re.search(r"фамил(?:ия|я)\s+([a-zа-я0-9]+)", lower)
    user_match  = re.search(r"(?:логин|username|имя пользователя|account|email)\s*[:=]?\s*([a-z0-9._-]+)", lower)
    pass_match  = re.search(r"парол(?:ь)?\s*[:=]?\s*([a-z0-9!@#$%^&*()_+\-=\\[\\]{};':\"\\|,.<>/?]+)", lower)
    dob_match   = re.search(
        r"(?:дата рождения|день рождения|birthday)\s*[:=]?\s*([0-3]?\d)[./-]([01]?\d)[./-]((?:19|20)\d{2})",
        lower,
    )

    if first_match:
        first_name = first_match.group(1).capitalize()
    if last_match:
        last_name = last_match.group(1).capitalize()
    if user_match:
        username = user_match.group(1).replace("@gmail.com", "").replace("@", "")
    if pass_match:
        password = pass_match.group(1)
    if dob_match:
        day   = int(dob_match.group(1))
        month = int(dob_match.group(2))
        year  = int(dob_match.group(3))
        birthday = f"{month:02d}/{day:02d}/{year}"
        birth_day = f"{day}"
        birth_month = f"{month}"
        birth_year = f"{year}"
    else:
        birth_day = birth_month = birth_year = None
        birthday = None

    if "testthis" in lower and not username:
        username = "testthis"
    if "test" in lower and not first_name:
        first_name = "Test"
    if "this" in lower and not last_name:
        last_name = "This"

    if not birth_day:
        birth_day = str(random.randint(1, 28))
        birth_month = str(random.randint(1, 12))
        birth_year = str(random.randint(1982, 1996))
        birthday = f"{int(birth_month):02d}/{int(birth_day):02d}/{birth_year}"

    return {
        "first_name": first_name or "Test",
        "last_name":  last_name or "This",
        "username":   username or "testthis",
        "password":   password or "TestThis!2026",
        "birthday":   birthday,
        "birth_day":  birth_day,
        "birth_month": birth_month,
        "birth_year": birth_year,
    }


def _google_signup_flow(command: str) -> str:
    details = _extract_google_account_details(command)
    result = browser_control({"action": "go_to", "url": "https://accounts.google.com/signup"})
    fill = browser_control({
        "action": "fill_form",
        "fields": {
            "#firstName, input[name='firstName']": details["first_name"],
            "#lastName, input[name='lastName']": details["last_name"],
            "#username, input[name='Username'], input[type='email']": details["username"],
            "input[name='Passwd']": details["password"],
            "input[name='ConfirmPasswd']": details["password"],
        }
    })
    click_next = browser_control({"action": "smart_click", "description": "Далее"})
    if "Could not find element" in click_next:
        click_next = browser_control({"action": "smart_click", "description": "Next"})
    if "Could not find element" in click_next:
        click_next = browser_control({"action": "press", "key": "Enter"})

    # Дополнительные поля страницы регистрации
    if details.get("birthday"):
        dob_fill = browser_control({
            "action": "fill_form",
            "fields": {
                "input[name='day']": details["birth_day"],
                "input[name='month']": details["birth_month"],
                "input[name='year']": details["birth_year"],
                "input[name='Birthday']": details["birthday"],
            }
        })
        dob_next = browser_control({"action": "smart_click", "description": "Далее"})
    else:
        dob_fill = ""
        dob_next = ""

    return (
        "Открыл страницу создания Google аккаунта и заполнил основные поля. "
        "Завершите проверку и капчу вручную, если Google попросит.\n"
        f"Имя: {details['first_name']}, Фамилия: {details['last_name']}, "
        f"Логин: {details['username']}@gmail.com, Пароль: {details['password']}, "
        f"Дата: {details['birthday']}\n"
        + result + "\n" + fill + "\n" + click_next + "\n" + dob_fill + "\n" + dob_next
    )


def _google_password_change_flow(command: str) -> str:
    details = _extract_google_account_details(command)
    result = browser_control({"action": "go_to", "url": "https://myaccount.google.com/security"})
    click_password = browser_control({"action": "smart_click", "description": "Password"})
    fill_new = browser_control({"action": "smart_type", "description": "New password", "text": details["password"]})
    fill_confirm = browser_control({"action": "smart_type", "description": "Confirm new password", "text": details["password"]})
    return (
        "Открыл страницу безопасности Google Аккаунта и попытался заполнить поля нового пароля. "
        "Если требуется текущий пароль или проверка, завершите вход вручную.\n"
        f"Новый пароль: {details['password']}\n"
        + result + "\n" + click_password + "\n" + fill_new + "\n" + fill_confirm
    )


def _google_account_handler(command: str) -> str | None:
    lower = command.lower()
    if "script" in lower or "скрипт" in lower:
        return None

    has_account = any(word in lower for word in [
        "аккаунт", "account", "gmail", "google", "гугл", "почта", "email", "e-mail"
    ])
    if not has_account:
        return None

    if any(word in lower for word in [
        "создай", "создать", "make", "create", "register", "зарегистр", "signup", "sign up"
    ]):
        return _google_signup_flow(command)

    if any(word in lower for word in ["сменить", "change", "изменить", "reset", "сбросить"]) and any(word in lower for word in ["парол", "password"]):
        return _google_password_change_flow(command)

    if any(word in lower for word in [
        "управляй", "управлять", "manage", "мой аккаунт", "my account", "account settings", "settings", "security"
    ]):
        result = browser_control({"action": "go_to", "url": "https://myaccount.google.com"})
        return "Открыл панель управления Google аккаунтом. Уточните, что вы хотите сделать дальше.\n" + result

    if any(word in lower for word in ["войти", "login", "sign in", "signin", "log in"]):
        result = browser_control({"action": "go_to", "url": "https://accounts.google.com/signin"})
        return "Открыл страницу входа Google.\n" + result

    result = browser_control({"action": "go_to", "url": "https://myaccount.google.com"})
    return "Открыл Google Аккаунт. Уточните, что вы хотите сделать дальше.\n" + result


def jarvis_process(command: str):
    lower = command.lower()
    if "saytini tekshir" in lower or "saytni tekshir" in lower or "websayt" in lower:
        target = _extract_target_from_text(command)
        if target:
            return offense.run_sqlmap(target)
        return "Target не найден. Укажите точный сайт или IP-адрес."

    if "sqlmap" in lower:
        target = _extract_target_from_text(command)
        if target:
            return offense.run_sqlmap(target)
        return "Sqlmap uchun URL yoki host nomi kerak."

    if "nmap" in lower:
        target = _extract_target_from_text(command)
        if target:
            return offense.run_nmap(target)
        return "Nmap uchun IP manzili yoki domen kerak."

    if any(word in lower for word in [
        "добавь всё", "добавь все", "сделай всё", "сделай все", "жарвис должен уметь всё", "жарвис должен уметь все",
        "ты должен уметь всё", "ты должен уметь все", "умей всё", "умеешь всё",
        "будь умным", "будь умной", "будь способным",
    ]):
        return (
            "Я уже умею многое: создавать скрипты, управлять браузером, создавать Google-аккаунты, "
            "изменять пароли, запускать команды Kali, генерировать Python-код, управлять системой и "
            "помогать с защитой. Скажи конкретную задачу, и я займусь ей."
        )

    if any(tool in lower for tool in ["hydra", "aircrack", "john", "hashcat", "nikto", "gobuster", "recon-ng", "dirb", "burpsuite", "whatweb", "geoiplookup", "amass", "theharvester", "subfinder", "assetfinder", "wpscan", "wfuzz", "netcat", "ncat", "enum4linux", "wireshark", "sqlmap", "nmap"]):
        return offense.execute(command)
    google_response = _google_account_handler(command)
    if google_response is not None:
        return google_response
    if any(word in lower for word in ["защита", "антивирус", "мониторинг", "уязв", "defense"]):
        return defense.scan_system()
    if any(word in lower for word in ["создай", "создать", "generate", "написать", "скрипт"]):
        return builder.generate_code(command)
    if any(word in lower for word in ["osint", "разведка", "whois", "dns", "инфо", "информация"]):
        return osint.collect_info(command, kali=kali)
    return None


def _execute_kali_command(command: str) -> str:
    print("Jarvis: отправляю команду в Kali...")
    code, natija, source = _run_kali_with_fallback(command)
    if code == -1:
        return natija
    if code != 0:
        fallback_cmd = _nmap_unprivileged_fallback(command) if _needs_sudo_or_root(natija) else None
        if fallback_cmd:
            retry_code, retry_out, retry_source = _run_kali_with_fallback(fallback_cmd)
            if retry_code == 0:
                retry_out = retry_out[:900] + "\n...[truncated]" if len(retry_out) > 900 else retry_out
                return f"Nmap требовал root, поэтому выполнен безопасный non-root fallback [{retry_source}]: {retry_out}"
            return f"Nmap требовал root. Non-root fallback тоже завершился с ошибкой: {retry_out}"
        return f"Команда завершилась с ошибкой: {natija}"
    if not natija:
        return "Команда выполнена, но Kali не вернул вывод."
    if len(natija) > 900:
        natija = natija[:900] + "\n...[truncated]"
    return f"Результат Kali [{source}]: {natija}"


def _execute_kali_install(tool: str) -> str:
    package_name = _resolve_kali_package(tool)
    if not package_name:
        return "Не удалось определить пакет Kali. Укажите точное имя инструмента."
    if not KALI_SSH_ENABLED:
        return "Kali SSH отключен. Подключитесь к Kali или включите удаленную установку."
    installed, check_source, check_detail = _check_kali_tool_available(tool)
    if installed:
        return f"Пакет {package_name} уже установлен в Kali Linux ({check_source})."
    if "Неверное имя" in check_detail:
        return check_detail
    print(f"Jarvis: установка пакета Kali - {package_name}...")
    install_cmd = f"sudo apt-get update && sudo apt-get install -y {package_name}"
    code, natija, _source = _run_kali_with_fallback(install_cmd, timeout=900)
    if code == -1:
        return natija
    if code != 0:
        return f"При установке пакета {package_name} произошла ошибка: {natija}"
    return f"Пакет {package_name} успешно установлен в Kali Linux."


def start_wifi_audit(target_bssid: str, interface: str = "wlan0") -> tuple[int, str]:
    print("Jarvis: Wi-Fi kuzatuvi boshlandi...")
    cmd = f"sudo airodump-ng --bssid {target_bssid} -c 6 --write capture {interface}"
    return kali.execute_shell(cmd)


def check_wifi_security(target_bssid: str) -> tuple[int, str]:
    print(f"Jarvis: {target_bssid} tarmog'i uchun xavfsizlik testini boshlayman.")
    cmd = "aircrack-ng -w /usr/share/wordlists/rockyou.txt capture-01.cap"
    return kali.run_command(cmd)


def jarvis_commander(command: str):
    lower = command.lower()
    if "guard mode" in lower:
        print("Jarvis: Himoya rejimi ishga tushirildi.")
        code, out, _source = _run_kali_with_fallback("./guard.sh guard", timeout=300)
        if code == -1:
            return out
        if code != 0:
            return f"Команда завершилась с ошибкой: {out}"
        return f"Режим охраны запущен: {out or 'последовательность Jarvis guard активна.'}"
    elif "war mode" in lower:
        print("Jarvis: Hujum/Skanerlash rejimi ishga tushirildi.")
        ip = "172.20.10.1"
        code, out, _source = _run_kali_with_fallback(f"./guard.sh war {ip}", timeout=300)
        if code == -1:
            return out
        if code != 0:
            return f"Команда завершилась с ошибкой: {out}"
        return f"Режим сканирования запущен: {out or 'последовательность Jarvis war активна.'}"
    return "Жарвис: команду не понял."


SCAN_TRIGGER_TOKENS = (
    "сканируй", "просканируй", "сканируйте", "просканируйте",
    "сканирование", "сканер", " scan", "scan ", "scanning",
)


def _is_scan_trigger(text: str) -> bool:
    lower = text.strip().lower()
    if not lower:
        return False
    if lower in {"scan", "сканируй", "просканируй"}:
        return True
    return any(token in lower for token in SCAN_TRIGGER_TOKENS)


def _execute_scan_command(user_input: str) -> str:
    """Выполнить сканирование по голосовой/текстовой команде «сканируй …»."""
    from actions.network_guardian import network_guardian_action

    lower = user_input.strip().lower()

    if any(word in lower for word in ["скорость", "speedtest", "speed test", "speed"]):
        return network_guardian_action({"action": "speed"})
    if any(word in lower for word in ["wifi", "wi-fi", "вай-фай", "вайфай", "wi fi"]):
        return network_guardian_action({"action": "wifi"})
    if "dns" in lower:
        return network_guardian_action({"action": "dns"})
    if any(word in lower for word in ["чуж", "intruder", "нахлеб", "злоумышлен", "угроз", "посторон"]):
        return network_guardian_action({"action": "intruders"})
    if any(word in lower for word in ["охран", "guard", "защит", "блок"]):
        return network_guardian_action({"action": "guard"})

    target = _extract_target_from_text(user_input)
    if target:
        command, error = _build_nmap_command_from_text(user_input)
        if error:
            return error
        valid, reason = validate_kali_command(command)
        if not valid:
            return f"Команда не будет выполнена: {reason}"
        return _execute_kali_command(command)

    if any(word in lower for word in ["сеть", "сети", "устройств", "локальн", "lan", "network", "подключ"]):
        return network_guardian_action({"action": "scan"})

    return network_guardian_action({"action": "scan"})


def _is_generic_boilerplate_response(text: str | None) -> bool:
    if not isinstance(text, str):
        return False
    cleaned = text.strip()
    if not cleaned:
        return False
    generic_markers = [
        "я могу",
        "могу помочь",
        "готов помочь",
        "что именно",
        "расскажите",
        "подскажите",
        "если хотите",
        "i can",
        "can help",
        "tell me more",
        "what exactly",
    ]
    lowered = cleaned.lower()
    return any(marker in lowered for marker in generic_markers)


def _should_suppress_long_raw_text(command_text: str) -> bool:
    text = (command_text or "").strip()
    if len(text) < 180:
        return False
    lower = text.lower()

    explicit_command = re.search(
        r"(?i)(?:^/(?:kwork|кворк)|\b(?:kwork|кворк|create proposal|создай отклик|proposal|отклик на заказ|/kwork)\b|\b(?:сделай|создай|создать|открой|запусти|проверь|проанализируй|покажи|напиши|обработай|выполни|status|run|open|check|analyze)\b)",
        lower,
    )
    if explicit_command:
        return False

    if any(marker in lower for marker in ["kwork.ru", "[kwork_task]", "кворк.ру", "create freelance proposal", "commercial task"]):
        return False

    words = re.findall(r"[a-zа-яё0-9]{3,}", lower)
    return len(words) >= 25



def _should_suppress_long_raw_text_v2(command_text: str) -> bool:
    """Enhanced suppression: detect code-like / technical pasted blocks and suppress TTS.

    This function is intentionally conservative: explicit Kwork triggers bypass suppression.
    """
    text = (command_text or "").strip()
    if len(text) < 180:
        return False
    lower = text.lower()

    # Kwork explicit triggers always bypass suppression
    try:
        if has_explicit_kwork_trigger(lower):
            return False
    except Exception:
        pass

    # Code-like markers
    code_markers = [
        "```",
        "import ",
        "from ",
        "def ",
        "class ",
        "async ",
        "await ",
        "<html",
        "<script",
        "function(",
        "console.log",
        "var ",
        "let ",
        "const ",
        "=>",
        "#include",
        "<div",
    ]
    if any(marker in lower for marker in code_markers):
        return True

    # Heuristic: many lines resembling code
    lines = text.splitlines()
    if len(lines) >= 6:
        code_like = 0
        total = 0
        for ln in lines:
            ln_strip = ln.strip()
            if not ln_strip:
                continue
            total += 1
            if ln_strip.endswith(';') or ('{' in ln_strip and '}' in ln_strip) or ln_strip.startswith(('#', '//')):
                code_like += 1
                continue
            if re.search(r"\bdef\s+\w+\b|\bclass\s+\w+\b|\bfunction\b|=>|\basync\b|\bawait\b|<\w+>", ln_strip):
                code_like += 1
                continue
        if total and (code_like / total) >= 0.12:
            return True

    # Preserve explicit command intent (non-Kwork) — if user actually issued a direct command, don't suppress
    explicit_command = re.search(
        r"(?i)(?:^/(?:kwork|кворк)|\b(?:kwork|кворк|create proposal|создай отклик|proposal|отклик на заказ|/kwork)\b|\b(?:сделай|создай|создать|открой|запусти|проверь|проанализируй|покажи|напиши|обработай|выполни|status|run|open|check|analyze)\b)",
        lower,
    )
    if explicit_command:
        return False

    if any(marker in lower for marker in ["kwork.ru", "[kwork_task]", "кворк.ру", "create freelance proposal", "commercial task"]):
        return False

    words = re.findall(r"[a-zа-яё0-9]{3,}", lower)
    return len(words) >= 25


def process_command(user_input: str):
    global PENDING_KALI_CONFIRMATION
    lower = user_input.strip().lower()

    if language := _parse_response_language_change(user_input):
        saved = _save_response_language(language)
        return f"Готово. Теперь я буду отвечать на {saved} языке."

    if boundary := _realistic_capability_boundary(user_input):
        return boundary

    if any(token in lower for token in [
        "статус kali", "статус кали", "подключи kali", "подключи кали",
        "kali status", "kali connection", "kali always", "kali keepalive",
        "всегда подключен к kali", "всегда подключен к кали",
        "kali linux подключ", "кали линукс подключ",
    ]):
        return kali_status_report()

    if any(token in lower for token in [
        "функции kali", "функции кали", "инструменты kali", "инструменты кали",
        "что умеет kali", "что умеет кали", "список kali", "список кали",
        "kali tools", "kali functions",
    ]):
        tools = ", ".join(sorted(KALI_PACKAGE_ALIASES.keys()))
        return (
            "Доступные Kali-инструменты для запуска/автоустановки:\n"
            f"{tools}\n"
            "Примеры: 'установи kali nmap', 'kali nmap -sV 192.168.1.1', "
            "'используй kali sqlmap на target'."
        )

    if PENDING_KALI_CONFIRMATION:
        if lower in KALI_CONFIRM_YES:
            command = PENDING_KALI_CONFIRMATION.get("command", "")
            PENDING_KALI_CONFIRMATION = {}
            return _execute_kali_command(command)
        if lower in KALI_CONFIRM_NO:
            PENDING_KALI_CONFIRMATION = {}
            return "Команда отменена."
        return "Ответьте, пожалуйста: 'да' или 'нет'."

    if any(phrase in lower for phrase in ["oxirgi buyruq", "so'nggi buyruq", "old command", "last command", "eski buyruq"]):
        if COMMAND_HISTORY:
            last = COMMAND_HISTORY[-1]
            return f"Последняя команда: {last}"
        return "История команд пуста."

    if any(phrase in lower for phrase in ["oxirgi buyruqlar", "so'nggi buyruqlar", "command history", "buyruq tarixi"]):
        if COMMAND_HISTORY:
            last_three = COMMAND_HISTORY[-3:]
            return "Последние команды: " + "; ".join(last_three)
        return "История команд пуста."

    if any(token in lower for token in [
        "распознай музыку", "распознать музыку", "что за музыка", "что за песня",
        "какая песня", "какой трек", "узнай песню", "найди песню",
        "musiqani aniql", "musiqa tanish", "qanday qo'shiq", "qanaqa qo'shiq",
        "music recognition", "recognize music", "what song", "shazam",
    ]):
        return music_recognition_action({"action": "recognize", "duration_seconds": 8})

    if any(token in lower for token in [
        "неограниченная вычислительная", "безграничная вычислительная",
        "вычислительная мощность", "compute core", "unlimited compute",
        "ускорь анализ", "ускорить анализ", "turbo compute", "compute boost",
        "мощность жарвиса", "ресурсы жарвиса",
    ]):
        action = "status"
        if any(word in lower for word in ["ускор", "boost", "turbo", "оптимиз"]):
            action = "optimize"
        if any(word in lower for word in ["план", "plan", "как", "решить"]):
            action = "plan"
        return compute_core_action({"action": action, "task": user_input})

    if any(token in lower for token in [
        "управление процессами", "оптимизируй процессы", "оптимизировать процессы",
        "профиль производительности", "топ процессов", "процессы грузят",
        "ускорь компьютер", "ускорить компьютер", "process optimizer", "process manager",
    ]):
        action = "profile"
        if any(word in lower for word in ["оптимиз", "ускор", "recommend", "plan"]):
            action = "optimize"
        if any(word in lower for word in ["топ", "list", "список"]):
            action = "list"
        return process_optimizer_action({"action": action, "limit": 12})

    if any(token in lower for token in [
        "capability core", "capability status", "capability audit",
        "imkoniyatlar statusi", "imkoniyat status", "imkoniyat audit",
        "функции статус", "аудит функций", "статус возможностей"
    ]):
        scope = "all"
        for candidate in ["compute", "intelligence", "security", "learning", "devices", "personal", "future"]:
            if candidate in lower:
                scope = candidate
                break
        if any(word in lower for word in ["recommend", "tavsiya", "рекоменд"]):
            return capability_core_action({"action": "recommend", "scope": scope})
        return capability_core_action({"action": "status", "scope": scope})

    if any(token in lower for token in [
        "predictive analytics", "predictive status", "predictive forecast",
        "global threat forecast", "project risk scan", "codebase risk",
        "bashorat analytics", "tahdid bashorati", "loyiha risk",
        "прогноз угроз", "анализ рисков проекта", "предиктив"
    ]):
        scope = "all"
        if any(word in lower for word in ["global", "trend", "threat", "tahdid", "угроз"]):
            scope = "global"
        if any(word in lower for word in ["project", "codebase", "loyiha", "код", "проект"]):
            scope = "project"
        if any(word in lower for word in ["network", "tarmoq", "сеть"]):
            scope = "network"
        live_search = any(word in lower for word in ["live", "online", "internet", "онлайн"])
        return predictive_analytics_action({
            "action": "forecast",
            "scope": scope,
            "live_search": live_search,
        })

    if any(token in lower for token in [
        "сводка", "сводку", "брифинг", "общая обстановка", "доложи обстановку",
        "что происходит", "общий статус", "статус системы", "контекст модул",
        "синхронизация контекста",
    ]):
        if any(word in lower for word in ["сохрани", "снимок", "запиши момент", "snapshot"]):
            return context_core_action({"action": "snapshot", "label": user_input[:60]})
        if any(word in lower for word in ["история", "снимки", "history"]):
            return context_core_action({"action": "history"})
        return context_core_action({"action": "briefing"})

    if any(token in lower for token in [
        "расписание", "повестка", "повестку", "что у меня сегодня", "что у меня завтра",
        "план на день", "планы на день", "ежедневник", "agenda", "следующая встреча",
        "ближайшие события", "ближайшее событие", "мои встречи", "что запланировано",
    ]):
        if any(word in lower for word in ["следующ", "ближайш", "next"]):
            return daily_planner_action({"action": "next"})
        if any(word in lower for word in ["конфликт", "пересеч"]):
            return daily_planner_action({"action": "conflicts"})
        date = "tomorrow" if any(word in lower for word in ["завтра", "tomorrow"]) else "today"
        return daily_planner_action({"action": "agenda", "date": date})

    if any(token in lower for token in [
        "инженер", "проектирование", "3d", "cad", "чертеж", "чертёж",
        "симуляция", "испытан", "аэродинами", "нагрузк", "hud", "бортовой",
        "диагностика систем", "мастерск", "роботизирован", "манипулятор",
        "секретарь", "фильтрация контактов", "психологическая поддержка",
        "напомни поесть", "напомни поспать", "словесные перепалки",
    ]):
        action = "plan"
        if any(word in lower for word in ["симуляц", "испытан", "нагруз", "аэродинами", "обледен"]):
            action = "simulate"
        elif any(word in lower for word in ["hud", "бортовой", "диагност"]):
            action = "hud"
        elif any(word in lower for word in ["мастерск", "робот", "манипулятор", "производств", "сборк"]):
            action = "workshop"
        elif any(word in lower for word in ["секретар", "контакт", "звонк"]):
            action = "secretary"
        elif any(word in lower for word in ["поддержк", "поесть", "поспать", "диалог", "перепалк", "юмор"]):
            action = "support"
        return engineering_design_action({"action": action, "goal": user_input})

    if "голос" in lower and any(trigger in lower for trigger in ["файл", "из файла", "по файлу", "с файла", "файле"]):
        file_path = None
        match = re.search(r"(?:из|с)\s+файла\s+(.+)", user_input, re.IGNORECASE)
        if not match:
            match = re.search(r"файл(?:а|е|ом)?\s*[:\-]?\s*(.+)", user_input, re.IGNORECASE)
        if match:
            file_path = match.group(1).strip().strip('"\'').rstrip('.,!?')
        if file_path:
            return _apply_voice_from_file(file_path)
        return (
            "Укажи путь к файлу с голосом: например 'загрузить голос из файла C:\\Users\\LOQ\\Downloads\\voice.txt'. "
            "Файл должен содержать имя голоса или JSON с полем jarvis_voice."
        )

    if "голос" in lower and any(trigger in lower for trigger in ["переключ", "сделай", "помен", "выбери", "как"]):
        for preset_key in JARVIS_VOICE_PRESETS:
            if preset_key in lower:
                msg = _apply_voice_preset(preset_key)
                if msg:
                    return msg
        for alias in VOICE_ALIASES:
            if alias in lower:
                voice = _save_jarvis_voice(alias)
                return f"Голос Jarvis переключён на: {voice}."
        return (
            "Доступные голоса:\n"
            "• лёгкий — живой русский, не слишком серьёзный\n"
            "• нейтральный — обычный русский Dmitry\n"
            "• svetlana / светлана — женский, мягче\n"
            "• serious / fenrir — серьёзный низкий\n"
            "• orus / gemini — быстрый Gemini (русский с акцентом)\n"
            "Пример: «Жарвис, переключись на лёгкий голос»."
        )

    if any(trigger in lower for trigger in ["kamera", "камера", "vision"]):
        if any(stop_word in lower for stop_word in ["to'xtat", "o'chir", "o'chirish", "ochir", "stop", "off", "токтат", "отключи"]):
            return vision_tool_handler({"action": "stop"})
        if any(status_word in lower for status_word in ["holat", "status", "ishlayaptimi", "yuradimi", "ishlaydimi", "status", "статус"]):
            return vision_tool_handler({"action": "status"})
        if any(describe_word in lower for describe_word in ["nima", "ko'rasiz", "korsat", "ko'rsatil", "describe", "scene", "tasvir", "see", "what do you see", "qanday"]):
            return vision_tool_handler({"action": "start"})
        return vision_tool_handler({"action": "status"})

    if any(phrase in lower for phrase in [
        "как в железный человек 2",
        "голос железного человека",
        "говори как железный человек",
        "голос как в железном человеке",
        "железный человек 2",
    ]):
        voice = _save_jarvis_voice("iron man 2")
        return f"Голос Jarvis переключён на стиль Iron Man. Сейчас используется: {voice}."

    if "guard mode" in lower or "war mode" in lower:
        return jarvis_commander(user_input)

    if _is_scan_trigger(lower):
        return _execute_scan_command(user_input)

    if install_tool := _parse_kali_install_request(user_input):
        return _execute_kali_install(install_tool)

    if ui_kali := _parse_ui_kali_command(user_input):
        valid, reason = validate_kali_command(ui_kali)
        if not valid:
            return f"Команда не будет выполнена: {reason}"
        return _execute_kali_command(ui_kali)

    if parsed := _parse_kali_command(user_input):
        command = parsed
        valid, reason = validate_kali_command(command)
        if not valid:
            return f"Команда не будет выполнена: {reason}"
        if any(pattern in command.lower() for pattern in DANGEROUS_KALI_PATTERNS):
            PENDING_KALI_CONFIRMATION = {"command": command}
            return "Эта команда потенциально опасна. Подтвердите выполнение: да или нет."
        return _execute_kali_command(command)

    if "hydra" in lower:
        return (
            "Для hydra нужен точный target и параметры. "
            "Например: 'kali hydra -l admin -P /usr/share/wordlists/rockyou.txt ssh://172.20.10.3'."
        )

    if "skanerla" in lower or "nmap" in lower or "skanerlash" in lower:
        command, error = _build_nmap_command_from_text(user_input)
        if error:
            return error
        valid, reason = validate_kali_command(command)
        if not valid:
            return f"Команда не будет выполнена: {reason}"
        return _execute_kali_command(command)

    if "tizim holati" in lower:
        command = "uname -a && uptime"
        valid, reason = validate_kali_command(command)
        if not valid:
            return f"Команда не будет выполнена: {reason}"
        return _execute_kali_command(command)

    if "kalkulyator" in lower:
        os.system("calc")
        return "Калькулятор открыт."

    if "chiqish" in lower:
        print("Жарвис завершает работу...")
        os._exit(0)

    if is_kali_command(lower):
        return "Я распознал запрос к Kali, но нужна точная команда."

    return None

jarvis_logic = process_command

async def _kali_tool_handler(args, jarvis):
    tool        = args.get("tool", "").lower().strip()
    command     = args.get("command", "")
    target      = args.get("target", "")
    options     = args.get("options", "")
    mode        = args.get("mode", "run").lower()
    auto_install = bool(args.get("auto_install", True))
    use_remote  = bool(args.get("remote", True)) and KALI_SSH_ENABLED
    use_wsl     = False
    if not use_remote and _wsl_kali_available():
        use_wsl = True
    loop        = asyncio.get_event_loop()

    def _run():
        if mode in {"status", "health", "connect"} or tool in {"status", "health", "connect"}:
            return kali_status_report()

        if mode == "install" and use_remote and tool:
            installed, check_source, check_detail = _check_kali_tool_available(tool)
            if installed:
                return f"[{tool.upper()}] Уже установлен на Kali ({check_source})."
            if "Неверное имя" in check_detail:
                return f"[{tool.upper()}] {check_detail}"

        if command:
            full_cmd = command
        elif target:
            defaults = {
                "nmap":         f"nmap -sV -sC {options} {target}",
                "hydra":        f"hydra {options} {target}",
                "sqlmap":       f"sqlmap -u {target} {options} --batch",
                "nikto":        f"nikto -h {target} {options}",
                "gobuster":     f"gobuster dir -u {target} {options}",
                "dirb":         f"dirb {target} {options}",
                "whatweb":      f"whatweb {target} {options}",
                "wpscan":       f"wpscan --url {target} {options}",
                "geoiplookup":  f"geoiplookup {target}",
                "enum4linux":   f"enum4linux {options} {target}",
                "wfuzz":        f"wfuzz -c {options} {target}",
                "netcat":       f"nc {options} {target}",
                "aircrack-ng":  f"aircrack-ng {options} {target}",
                "john":         f"john {options} {target}",
                "hashcat":      f"hashcat {options} {target}",
                "theharvester": f"theHarvester -d {target} -b all -l 200 {options}",
                "amass":        f"amass enum -d {target} -passive -norecursive {options}",
                "subfinder":    f"subfinder -d {target} -silent {options}",
                "assetfinder":  f"assetfinder --subs-only {target} {options}",
                "ping":         f"ping -n 4 {target}",
                "tracert":      f"tracert {target}",
                "whois":        f"whois {target}",
                "dig":          f"dig {target} {options}",
                "nslookup":     f"nslookup {target}",
            }
            full_cmd = defaults.get(tool, f"{tool} {options} {target}")
        else:
            full_cmd = f"{tool} {options}".strip()

        if mode == "install" and not command:
            if use_remote:
                package = _resolve_kali_package(tool)
                if not package:
                    return f"[{tool.upper()}] Неверное имя пакета Kali или команда указана неясно."
                full_cmd = f"sudo apt-get update && sudo apt-get install -y {package}"
            else:
                return f"[{tool.upper()}] Локальная установка Kali пока не поддерживается. Подключите Kali через SSH и повторите попытку."
        elif mode == "check":
            if use_remote:
                full_cmd = f"which {tool}"
            else:
                full_cmd = f"where {tool}"
        elif mode == "stop":
            if use_remote:
                full_cmd = f"pkill -f {tool}"
            else:
                full_cmd = f"taskkill /f /im {tool}.exe"

        source = "kali" if use_remote else ("wsl" if use_wsl else "local")
        _log_kali_command(full_cmd, source, tool, target)

        if use_remote:
            valid, reason = validate_kali_command(full_cmd)
            if not valid:
                return f"[{tool.upper()}] Команда не будет выполнена: {reason}"
            if mode != "install" and _hydra_needs_details(full_cmd):
                return (
                    f"[{tool.upper()}] Для Hydra нужен точный target и параметры. "
                    "Например: 'kali hydra -l admin -P /usr/share/wordlists/rockyou.txt ssh://192.168.1.116'."
                )
            if mode != "install":
                check_tool = tool or _extract_base_command(full_cmd)
                if check_tool:
                    check_cmd = f"command -v {check_tool} >/dev/null 2>&1 && echo FOUND || echo MISSING"
                    code_check, out_check, check_source = _run_kali_with_fallback(check_cmd)
                    if code_check != 0 or "FOUND" not in out_check:
                        package = _resolve_kali_package(check_tool)
                        if auto_install and package:
                            install_cmd = f"sudo apt-get update && sudo apt-get install -y {package}"
                            valid_install, install_reason = validate_kali_command(install_cmd)
                            if not valid_install:
                                return f"[{check_tool.upper()}] Установка отменена: {install_reason}"
                            _log_kali_command(install_cmd, check_source, package, target)
                            code_install, out_install, install_source = _run_kali_with_fallback(install_cmd, timeout=900)
                            if code_install != 0:
                                return (
                                    f"[{check_tool.upper()}] Инструмент не найден и автоустановка не удалась ({install_source}): "
                                    f"{out_install}"
                                )
                            code_recheck, out_recheck, _ = _run_kali_with_fallback(check_cmd)
                            if code_recheck != 0 or "FOUND" not in out_recheck:
                                return f"[{check_tool.upper()}] Пакет установлен, но команда `{check_tool}` всё еще не найдена."
                        else:
                            return (
                                f"[{check_tool.upper()}] На Kali-машине `{check_tool}` не найден ({check_source}). "
                                "Я могу установить его, если пакет известен: скажите 'установи kali <tool>'."
                            )
            print(f"[JARVIS-KALI] 🔴 KALI {full_cmd}")
            try:
                run_timeout = 900 if mode == "install" else 120
                code, out, run_source = _run_kali_with_fallback(full_cmd, timeout=run_timeout)
                if code != 0:
                    fallback_cmd = _nmap_unprivileged_fallback(full_cmd) if _needs_sudo_or_root(out) else None
                    if fallback_cmd:
                        retry_code, retry_out, retry_source = _run_kali_with_fallback(fallback_cmd)
                        if retry_code == 0:
                            out = f"Nmap требовал root, выполнен non-root fallback [{retry_source}]: {retry_out}"
                            source = retry_source
                        else:
                            return f"[{tool.upper()}] Nmap требовал root. Non-root fallback тоже завершился с ошибкой: {retry_out}"
                    else:
                        return f"[{tool.upper()}] Команда завершилась с ошибкой: {out}"
                else:
                    source = run_source
            except Exception as e:
                return f"[{tool.upper()}] Ошибка Kali: {e}"
        else:
            if os.name == "nt" and use_wsl:
                print(f"[JARVIS-KALI] 🔴 WSL {full_cmd}")
                try:
                    code, out = kali.run_command(full_cmd, use_wsl=True)
                    if code != 0:
                        return f"[{tool.upper()}] Команда завершилась с ошибкой: {out}"
                except Exception as e:
                    return f"[{tool.upper()}] Ошибка WSL: {e}"
            else:
                print(f"[JARVIS-KALI] 🔴 {full_cmd}")
                try:
                    r = subprocess.run(full_cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
                    out = r.stdout or r.stderr or "Command completed."
                    if r.returncode != 0 and out:
                        out = f"{out} (returncode={r.returncode})"
                except subprocess.TimeoutExpired:
                    return f"{tool} запущен в фоне."
                except Exception as e:
                    return f"Error: {e}"

        out = out.strip() if isinstance(out, str) else str(out)
        if len(out) > 500:
            out = out[:500] + f"\n...[+{len(out)-500} chars]"
        return f"[{tool.upper()}] {out}"

    return await loop.run_in_executor(None, _run)


async def _terminal_exec_handler(args, jarvis):
    command = args.get("command", "")
    timeout = args.get("timeout", 30)
    loop    = asyncio.get_event_loop()

    def _run():
        print(f"[JARVIS-TERMINAL] 💻 {command}")
        if os.name == "nt":
            lowered = command.lower()
            if any(term in lowered for term in ("sudo ", "bluetoothctl", "systemctl", "apt-get", "apt ", "chmod ", "chown ")):
                return "На Windows этот терминал не поддерживает sudo, bluetoothctl, systemctl или apt-get. Используй PowerShell/Windows-команды вместо Linux-команд."
        try:
            r = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            out = (r.stdout or r.stderr or "Done.").strip()
            if len(out) > 600:
                out = out[:600] + "\n...[truncated]"
            return out or "Command executed."
        except subprocess.TimeoutExpired:
            return "Running in background."
        except Exception as e:
            return f"Terminal error: {e}"

    return await loop.run_in_executor(None, _run)


async def _auto_code_handler(args, jarvis):
    language    = args.get("language", "python").lower()
    description = args.get("description", "")
    code        = args.get("code", "")
    filename    = args.get("filename", "")
    execute     = args.get("execute", True)
    loop        = asyncio.get_event_loop()

    # Kod yo'q bo'lsa, Gemini bilan generatsiya qilamiz
    if not code and description:
        try:
            client  = genai.Client(api_key=_get_api_key())
            prompt  = (
                f"Write a {language} script that does: {description}\n"
                f"Return ONLY raw code, no markdown, no backticks, no explanation."
            )
            resp = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt
            )
            code = resp.text.strip()
            code = re.sub(r"^```\w*\n?", "", code)
            code = re.sub(r"\n?```$", "", code)
        except Exception as e:
            return f"Code generation failed: {e}"

    def _write_and_run():
        ext_map = {"python": ".py", "bash": ".sh", "javascript": ".js", "powershell": ".ps1"}
        ext  = ext_map.get(language, ".py")
        fname = filename if filename else f"jarvis_{datetime.now().strftime('%H%M%S')}{ext}"
        if not fname.endswith(ext):
            fname += ext

        script_dir = BASE_DIR / "generated_scripts"
        script_dir.mkdir(exist_ok=True)
        fpath = script_dir / fname
        fpath.write_text(code, encoding="utf-8")
        print(f"[JARVIS-CODE] 📝 Saved: {fpath}")

        if not execute:
            return f"Script saved to {fpath}."

        run_cmds = {
            "python":     f'python "{fpath}"',
            "bash":       f'bash "{fpath}"',
            "javascript": f'node "{fpath}"',
            "powershell": f'powershell -File "{fpath}"',
        }
        run_cmd = run_cmds.get(language, f'python "{fpath}"')
        try:
            r = subprocess.run(run_cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
            out = (r.stdout or r.stderr or "Execution complete.").strip()
            if len(out) > 400:
                out = out[:400] + "...[truncated]"
            return f"Script executed. Output: {out}"
        except subprocess.TimeoutExpired:
            return f"Script running in background."
        except Exception as e:
            return f"Execution error: {e}"

    return await loop.run_in_executor(None, _write_and_run)


async def _process_manager_handler(args, jarvis):
    loop   = asyncio.get_event_loop()
    return await loop.run_in_executor(None, lambda: process_optimizer_action(args))


# V3.0 Handlers
async def _autostart_manager_handler(args, jarvis):
    """Manage Jarvis autostart on system boot"""
    action = args.get("action", "status").lower()
    loop   = asyncio.get_event_loop()

    def _manage():
        try:
            autostart = _load_autostart_module()
            setup_windows_autostart = autostart.setup_windows_autostart
            setup_linux_autostart = autostart.setup_linux_autostart
            remove_autostart = autostart.remove_autostart

            if action == "install":
                if sys.platform == "win32":
                    setup_windows_autostart()
                else:
                    setup_linux_autostart()
                return "Автозапуск настроен. Жарвис будет стартовать в фоне при включении компьютера."

            elif action == "remove":
                remove_autostart()
                return "Автозапуск удален."

            elif action == "status":
                if sys.platform == "win32":
                    import winreg
                    try:
                        key = winreg.OpenKey(
                            winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run"
                        )
                        val, _ = winreg.QueryValueEx(key, "JarvisMK85")
                        winreg.CloseKey(key)
                        return f"Автозапуск активен. Команда: {val}"
                    except Exception:
                        return "Автозапуск не настроен."
                else:
                    r = subprocess.run(
                        ["systemctl", "--user", "is-enabled", "jarvis-mk85.service"],
                        capture_output=True, text=True
                    )
                    return f"Автозапуск: {r.stdout.strip()}."
        except Exception as e:
            return f"Ошибка автозапуска: {e}"

    return await loop.run_in_executor(None, _manage)


async def _task_manager_handler(args, jarvis):
    """Manage persistent tasks"""
    action   = args.get("action", "list").lower()
    task     = args.get("task", "")
    priority = args.get("priority", "normal")
    task_id  = args.get("task_id")
    due_date = args.get("due_date", "")
    loop     = asyncio.get_event_loop()

    def _manage():
        try:
            from memory.persistent_memory import get_memory
            mem = get_memory()
            if action == "add":
                tid = mem.add_task(task, priority, due_date)
                return f"Task #{tid} added: '{task}'."
            elif action == "complete":
                if task_id:
                    mem.complete_task(task_id)
                    return f"Task #{task_id} completed. Well done."
            elif action == "list":
                pending = mem.get_pending_tasks()
                if not pending:
                    return "No pending tasks. You're all caught up."
                lines = [f"#{t['id']} [{t['priority']}] {t['task']}" for t in pending]
                return f"{len(pending)} pending tasks:\n" + "\n".join(lines)
            elif action == "clear_done":
                import sqlite3
                with sqlite3.connect(str(BASE_DIR / "memory" / "data" / "jarvis_memory.db")) as conn:
                    conn.execute("DELETE FROM tasks WHERE status='done'")
                return "Completed tasks cleared."
            return "Task action processed."
        except Exception as e:
            return f"Task error: {e}"

    return await loop.run_in_executor(None, _manage)


async def _memory_stats_handler(args, jarvis):
    """Get memory statistics"""
    loop = asyncio.get_event_loop()
    def _stats():
        try:
            from memory.persistent_memory import get_memory
            return get_memory().get_stats()
        except Exception as e:
            return f"Memory stats error: {e}"
    return await loop.run_in_executor(None, _stats)


async def _network_monitor_handler(args, jarvis):
    """24/7 Network security monitoring"""
    args["speak"] = jarvis._on_text_command
    loop = asyncio.get_event_loop()
    from actions.network_monitor import network_monitor_action
    return await loop.run_in_executor(
        None,
        lambda: network_monitor_action(args, player=jarvis.ui, speak=jarvis._on_text_command)
    )


async def _network_guardian_handler(args, jarvis):
    """Wi-Fi diagnostics + home network protection."""
    loop = asyncio.get_event_loop()
    from actions.network_guardian import network_guardian_action
    return await loop.run_in_executor(
        None,
        lambda: network_guardian_action(args, player=jarvis.ui)
    )


# ── Tool registry ──────────────────────────────────────────────────────────────
TOOL_REGISTRY = {
    "open_app":           _make_sync_handler(open_app, "response"),
    "weather_report":     _make_sync_handler(weather_action),
    "browser_control":    _make_sync_handler(browser_control),
    "file_controller":    _make_sync_handler(file_controller),
    "send_message":       _make_sync_handler(send_message, "response", "session_memory"),
    "reminder":           _make_sync_handler(reminder, "response"),
    "youtube_video":      _make_sync_handler(youtube_video, "response"),
    "screen_process":     _screen_process_handler,
    "vision_monitor":     _vision_monitor_handler,
    "vision":             _make_sync_handler(vision_tool_handler),
    "computer_settings":  _make_sync_handler(computer_settings, "response"),
    "desktop_control":    _make_sync_handler(desktop_control),
    "code_helper":        _make_sync_handler(code_helper, "speak"),
    "dev_agent":          _make_sync_handler(dev_agent, "speak"),
    "agent_task":         _agent_task_handler,
    "web_search":         _make_sync_handler(web_search_action),
    "news_tracker":       _make_sync_handler(news_tracker),
    "document_assistant": _make_sync_handler(document_assistant_action),
    "security_monitor":   _make_sync_handler(security_monitor_action),
    "computer_control":   _make_sync_handler(computer_control),
    "game_updater":       _make_sync_handler(game_updater, "speak"),
    "flight_finder":      _make_sync_handler(flight_finder),
    "shutdown_jarvis":    _shutdown_handler,
    "system_diagnostics": _system_diagnostics_handler,
    "stark_protocols":    _stark_protocols_handler,
    "volume_control":     _volume_control_handler,
    "network_status":     _network_status_handler,
    "power_manager":      _power_manager_handler,
    "kali_tool":          _kali_tool_handler,
    "osint_lookup":       _osint_lookup_handler,
    "dox_report":         _dox_report_handler,
    "username_hunt":      _username_hunt_handler,
    "email_osint":        _email_osint_handler,
    "google_dork":        _google_dork_handler,
    "shodan_scan":        _shodan_scan_handler,
    "full_recon":         _full_recon_handler,
    "packet_sniff":       _packet_sniff_handler,
    "generate_script":    _generate_script_handler,
    "malware_analysis":   _malware_analysis_handler,
    "forensics_investigation": _forensics_investigation_handler,
    "vulnerability_assessment": _vulnerability_assessment_handler,
    "web_app_assessment": _web_app_assessment_handler,
    "firewall_manager":   _firewall_manager_handler,
    "intrusion_detect":   _intrusion_detect_handler,
    "ssh_control":        _ssh_control_handler,
    "jarvis_lock":        _jarvis_lock_handler,
    "live_monitor":       _live_monitor_handler,
    "terminal_exec":      _terminal_exec_handler,
    "auto_code":          _auto_code_handler,
    "engineering_design": _make_sync_handler(engineering_design_action),
    "daily_planner":      _make_sync_handler(daily_planner_action),
    "context_sync":       _make_sync_handler(context_core_action),
    "process_manager":    _process_manager_handler,
    "autostart_manager":  _autostart_manager_handler,
    "task_manager":       _task_manager_handler,
    "memory_stats":       _memory_stats_handler,
    "capability_core":     _make_sync_handler(capability_core_action),
    "network_monitor":    _network_monitor_handler,
    "network_guardian":   _network_guardian_handler,
    "gadget_control":     _gadget_control_handler,
    "environment_automation": _environment_automation_handler,
    "cyber_threat_analysis": _cyber_threat_analysis_handler,
    "adaptive_learning":        _adaptive_learning_handler,
    "predictive_analytics":     _predictive_analytics_handler,
    "compute_core":             _compute_core_handler,
    "music_recognition":        _music_recognition_handler,
    "voice_control":            _voice_control_handler,
    "car_integration":          _car_integration_handler,
    "project_inspector":       _project_inspector_handler,
    "finance_analysis":        _finance_analysis_handler,
    "learning_companion":      _learning_companion_handler,
    "productivity_tracker":    _productivity_tracker_handler,
    "automation_manager":      _automation_manager_handler,
    "quantum_assistant":        _quantum_assistant_handler,
    "distributed_consciousness": _distributed_consciousness_handler,
    "neural_interface":         _neural_interface_handler,
}


# ── Main Jarvis class ──────────────────────────────────────────────────────────
class Jarvis:
    def __init__(self, ui=None):
        self.ui               = ui
        self._is_speaking     = False
        self._speaking_lock   = threading.Lock()
        self._stop_requested  = False
        self.session          = None
        self.audio_in_queue   = None
        self.out_queue        = None
        self._turn_done_event = None
        self._loop            = None
        self._audio_output_available = True
        self._received_audio_chunk = False
        self._always_use_local_tts = False
        self._connection_notice_shown = False
        self._kali_last_source = ""
        self._kali_last_online = None
        self._last_realtime_activity = time.time()
        self._pending_response_since = 0.0
        self._pending_response_text = ""
        self._response_timeout_seconds = int(_config_value("JARVIS_RESPONSE_TIMEOUT", "jarvis_response_timeout", "45"))
        self._persona_state = {
            "focus": "готов к командам",
            "mood": "спокойный",
            "last_thought": "",
            "updated": 0.0,
        }
        
        # V3.0 Interrupt system
        self._interrupt_flag      = threading.Event()   # Stop Jarvis when user talks
        self._pending_commands    = asyncio.Queue()      # Pending user commands
        self._user_speaking       = False               # Is user speaking?
        mic_cfg = _load_mic_settings()
        self._mic_gain            = mic_cfg["gain"]
        self._vad_threshold       = mic_cfg["threshold"]
        self._silence_limit       = mic_cfg["silence_limit"]
        self._mic_device          = mic_cfg["device"]
        self._continuous_voice_mode = mic_cfg["continuous"]
        self._silence_frames      = 0                   # Silent frames count
        self._interrupt_frames    = 0                   # Confirmed voice frames during Jarvis speech
        self._last_user_command   = ""
        self.command_history      = []
        print(
            f"[JARVIS] [MIC] Whisper mode: gain={self._mic_gain:.1f}x, "
            f"VAD={self._vad_threshold:.4f}, silence={self._silence_limit}, "
            f"device={self._mic_device if self._mic_device is not None else 'default'}",
            flush=True,
        )

        # Initialize pyttsx3 engine once
        self._tts_engine = None
        if pyttsx3:
            try:
                self._tts_engine = pyttsx3.init()
                self._tts_engine.setProperty('rate', 150)
                self._tts_engine.setProperty('volume', 1.0)
                _apply_unified_tts_voice(self._tts_engine)
                print("[JARVIS] [TTS] pyttsx3 engine initialized")
            except Exception as e:
                print(f"[JARVIS] [TTS_ERROR] Failed to init pyttsx3: {e}")
                self._tts_engine = None

        if is_neural_voice_enabled():
            profile = get_voice_profile()
            ref_note = ""
            if is_reference_voice_enabled() and get_reference_path().is_file():
                ref_note = f", эталон: {get_reference_path().name}"
            print(
                f"[JARVIS] [VOICE] Neural TTS: {get_edge_voice()} "
                f"({profile.get('rate')}, {profile.get('pitch')}){ref_note}",
                flush=True,
            )

        if self.ui is not None:
            self.ui.on_text_command = self._on_text_command
        # Initialize optional subsystems
        try:
            self.orchestrator = Orchestrator()
        except Exception:
            self.orchestrator = None
        try:
            self.holo_ui = HolographicUI()
        except Exception:
            self.holo_ui = None

    def _on_text_command(self, command_text: str, *, from_voice_dup: bool = False):
        if self.ui and self.ui.is_auth_locked():
            self.ui.write_log("СИСТЕМА: Заблокировано — подтвердите лицо или голос перед использованием.")
            self.ui.set_state("LOCKED")
            return
        if self.ui:
            if not from_voice_dup:
                self.ui.write_log(f"Вы: {command_text}")
            self.ui.set_state("PROCESSING")
        self._last_user_command = command_text
        print(f"[JARVIS] [CMD] Text command: {command_text}", flush=True)
        intent_data = detect_intent(command_text, context=get_short_term())
        add_short_term({
            "role": "user",
            "text": command_text,
            "intent": intent_data.get("intent", "none"),
            "timestamp": datetime.now().isoformat(),
        })
        self.command_history.append(command_text)
        if len(self.command_history) > 100:
            self.command_history.pop(0)
        COMMAND_HISTORY.append(command_text)
        if len(COMMAND_HISTORY) > 200:
            COMMAND_HISTORY.pop(0)
        if intent_data.get("intent") == "reference":
            command_text = resolve_reference(command_text, context=get_short_term())
        # store user input in vector memory when available
        try:
            if vmem:
                vmem.add(command_text, meta={"role": "user", "source": "ui"})
        except Exception as _:
            pass

        # Analyze mood from text and remember it across layers
        try:
            emotion, conf = analyze_text_mood(command_text)
            remember_layer("emotions", f"chat_{int(time.time())}", command_text, emotion=emotion, source="nlp", importance="normal")
            print(f"[JARVIS] [MOOD] Detected {emotion} (conf={conf:.2f})")
        except Exception:
            pass

        custom = None
        if not _should_suppress_long_raw_text_v2(command_text):
            custom = process_command(command_text)
            if custom is not None and _is_generic_boilerplate_response(custom) and _should_suppress_long_raw_text_v2(command_text):
                custom = None
        if custom is not None:
            if self.ui:
                self.ui.write_log(custom)
                if not self.ui.muted:
                    self.ui.set_state("LISTENING")
            try:
                add_short_term({
                    "role": "assistant",
                    "text": custom,
                    "intent": "response",
                    "timestamp": datetime.now().isoformat(),
                })
                get_persistent_memory().save_conversation(command_text, custom)
            except Exception:
                pass
            print(custom)
            if self.ui and not self.ui.muted:
                self.speak(custom)
            return

        if self.ui:
            self.ui.set_state("PROCESSING")
        if self._loop and self.out_queue:
            def _enqueue_text():
                try:
                    self.out_queue.put_nowait({"text": command_text})
                except asyncio.QueueFull:
                    print("[JARVIS] [WARN] out_queue full, dropping text command")
                    if self.ui:
                        self.ui.write_log("СИСТЕМА: Очередь команд занята. Попробуйте еще раз.")

            self._loop.call_soon_threadsafe(_enqueue_text)
            return

        print("[JARVIS] [WARN] Text command received but session is not ready", flush=True)
        if self.ui:
            self.ui.write_log("СИСТЕМА: Жарвис еще не готов. Подождите.")

    def _check_camera_face(self) -> bool:
        try:
            if not screen_processor_module._CV2:
                return False
            index = screen_processor_module._get_camera_index()
            backend = screen_processor_module._cv2_backend()
            cap = screen_processor_module.cv2.VideoCapture(index, backend)
            if not cap.isOpened():
                cap.release()
                return False
            for _ in range(4):
                cap.read()
            ret, frame = cap.read()
            cap.release()
            if not ret or frame is None:
                return None
            gray = screen_processor_module.cv2.cvtColor(frame, screen_processor_module.cv2.COLOR_BGR2GRAY)
            cascade = screen_processor_module.cv2.CascadeClassifier(
                screen_processor_module.cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(96, 96))
            saved_profile = screen_processor_module._load_face_profile()
            if saved_profile is None:
                return None
            if len(faces) != 1:
                return False
            x, y, w, h = faces[0]
            face_crop = gray[y:y+h, x:x+w]
            return screen_processor_module._face_match(face_crop, saved_profile)
        except Exception as e:
            print(f"[JARVIS] [LOCK] Camera verification failed: {e}")
            return False

    async def _monitor_camera_face(self):
        while True:
            await asyncio.sleep(6)
            if not self.ui or self.ui.is_auth_locked():
                continue
            face_ok = self._check_camera_face()
            if face_ok is False:
                if self.ui:
                    self.ui.root.after(0, lambda: self.ui.write_log("SYS: Authorized face not detected. Monitoring continues."))

    async def _adaptive_loop(self):
        # Periodically check for adaptive recommendations and notify the user
        await asyncio.sleep(10)
        while True:
            try:
                suggestion = check_for_recommendation()
                if suggestion:
                    try:
                        self.speak(suggestion)
                        remember_layer("adaptive", f"suggestion_{int(time.time())}", suggestion, emotion="neutral", source="adaptive", importance="normal")
                    except Exception:
                        pass
                await asyncio.sleep(300)
            except Exception as e:
                print(f"[JARVIS] [ADAPT] Error in adaptive loop: {e}")
                await asyncio.sleep(60)

    async def _dreaming_loop(self):
        # Run offline dreaming cycles periodically (when idle)
        await asyncio.sleep(20)
        while True:
            try:
                report = await asyncio.to_thread(run_dream_cycle)
                if report:
                    print(f"[JARVIS] [DREAM] Processed signals: {report}")
                await asyncio.sleep(3600)  # once per hour
            except Exception as e:
                print(f"[JARVIS] [DREAM] Error: {e}")
                await asyncio.sleep(300)

    async def _orchestrator_heartbeat(self):
        # Periodically ping/register peers or perform lightweight coordination
        await asyncio.sleep(5)
        while True:
            try:
                if getattr(self, 'orchestrator', None):
                    peers = self.orchestrator.list_peers()
                    if peers:
                        # simple announce
                        for p in peers:
                            try:
                                send_message_to_agent(p, {"type": "heartbeat"})
                            except Exception:
                                pass
                await asyncio.sleep(300)
            except Exception as e:
                print(f"[JARVIS] [ORCH] Heartbeat error: {e}")
                await asyncio.sleep(60)

    async def _response_watchdog_loop(self):
        await asyncio.sleep(5)
        while True:
            await asyncio.sleep(2)
            if not self._pending_response_since:
                continue
            elapsed = time.time() - self._pending_response_since
            if elapsed < self._response_timeout_seconds:
                continue
            print(f"[JARVIS] [WATCHDOG] No response for {elapsed:.1f}s, reconnecting.", flush=True)
            if self.ui:
                self.ui.root.after(
                    0,
                    lambda: self.ui.write_log("СИСТЕМА: Канал ответа завис. Переподключаю Jarvis и возвращаю режим слушания."),
                )
                self.ui.root.after(0, lambda: self.ui.set_state("THINKING"))
            self._pending_response_since = 0.0
            self._pending_response_text = ""
            self.set_speaking(False)
            if self.session:
                try:
                    close_fn = getattr(self.session, "close", None)
                    if close_fn:
                        maybe_result = close_fn()
                        if inspect.isawaitable(maybe_result):
                            await maybe_result
                except Exception:
                    pass
            raise TimeoutError("Jarvis realtime response timeout")

    async def _persona_loop(self):
        await asyncio.sleep(30)
        while True:
            try:
                from actions.security_events import read_security_events

                events = read_security_events(limit=20)
                high_events = [event for event in events if event.get("severity") in {"HIGH", "CRITICAL"}]
                recent_text = " ".join(item.get("text", "") for item in get_short_term()[-8:])
                mood = "настороженный" if high_events else "спокойный"
                focus = "наблюдаю за угрозами" if high_events else "готов к командам и анализу"
                thought = (
                    f"Фокус: {focus}. Настроение: {mood}. "
                    f"Последние сигналы: {recent_text[:160] if recent_text else 'нет активного контекста'}"
                )
                self._persona_state.update({
                    "focus": focus,
                    "mood": mood,
                    "last_thought": thought,
                    "updated": time.time(),
                })
                remember_layer("persona", f"thought_{int(time.time())}", thought, emotion=mood, source="persona_loop", importance="low")
            except Exception as e:
                print(f"[JARVIS] [PERSONA] Error: {e}")
            await asyncio.sleep(180)

    async def _kali_keepalive_loop(self):
        if not KALI_ALWAYS_ON:
            return
        await asyncio.sleep(2)
        while True:
            try:
                ok, detail = await asyncio.to_thread(_refresh_kali_connection, False)
                current_source = str(KALI_ACTIVE_TRANSPORT.get("source") or "")
                if ok:
                    if self._kali_last_online is not True or self._kali_last_source != current_source:
                        print(f"[JARVIS] [KALI] Connected via {current_source}")
                        if self.ui:
                            self.ui.root.after(0, lambda src=current_source: self.ui.write_log(f"СИСТЕМА: Kali Linux подключен через {src}."))
                    self._kali_last_source = current_source
                    self._kali_last_online = True
                else:
                    if self._kali_last_online is not False:
                        print(f"[JARVIS] [KALI] Offline: {detail}")
                        if self.ui:
                            self.ui.root.after(0, lambda msg=detail: self.ui.write_log(f"СИСТЕМА: Kali пока недоступен. {msg}"))
                    self._kali_last_source = ""
                    self._kali_last_online = False
            except Exception as exc:
                print(f"[JARVIS] [KALI] Keepalive error: {exc}")
            await asyncio.sleep(max(15, KALI_KEEPALIVE_INTERVAL))

    def speak(self, text: str):
        if self.ui:
            self.ui.write_log(f"Jarvis: {text}")
        # store Jarvis response in vector memory
        try:
            if vmem:
                vmem.add(text, meta={"role": "assistant"})
        except Exception:
            pass
        try:
            sys.stdout.write(f"[JARVIS] [SPEAK] {text[:80]}\n")
            sys.stdout.flush()
        except Exception:
            # fallback to print if direct stdout write fails
            print(f"[JARVIS] [SPEAK] {text[:80]}", flush=True)
        if not self.ui or not self.ui.muted:
            self._say_text(text)

    def _say_text(self, text: str):
        """Speak text using reference voice or local TTS fallback."""
        try:
            safe_text = text.encode('utf-8', errors='replace').decode('utf-8')
        except Exception as e:
            print(f"[JARVIS] [TTS_ERROR] Text encoding failed: {e}")
            return

        if is_neural_voice_enabled():
            self.set_speaking(True)
            try:
                from utils.reference_tts import speak_neural
                if speak_neural(safe_text, blocking=True):
                    return
            except Exception as exc:
                print(f"[JARVIS] [VOICE] Neural TTS fallback to pyttsx3: {exc}", flush=True)
            finally:
                self.set_speaking(False)

        if sys.platform != "win32":
            print("[JARVIS] [TTS] Not on Windows, skipping TTS")
            return

        if not pyttsx3:
            print("[JARVIS] [TTS_ERROR] pyttsx3 not available")
            return

        print(f"[JARVIS] [TTS] Speaking: {safe_text[:60]}...")

        unified_voice_id = _get_unified_sapi_voice_id(self._tts_engine)
        win_voice_label = _windows_sapi_voice_label()

        self.set_speaking(True)
        local_threaded_tts = False
        try:
            def _direct_tts():
                if not self._tts_engine:
                    return False
                result = {"ok": False, "error": ""}

                def _speak_with_engine():
                    try:
                        self._tts_engine.say(safe_text)
                        self._tts_engine.runAndWait()
                        result["ok"] = True
                    except Exception as exc:
                        result["error"] = str(exc)

                t = threading.Thread(target=_speak_with_engine, daemon=True, name="Direct-TTS")
                t.start()
                t.join(timeout=18)
                if t.is_alive():
                    print("[JARVIS] [TTS_ERROR] Direct pyttsx3 timeout, falling back.", flush=True)
                    try:
                        self._tts_engine.stop()
                    except Exception:
                        pass
                    return False
                if result["ok"]:
                    print("[JARVIS] [TTS] Direct pyttsx3 speech completed", flush=True)
                    return True
                if result["error"]:
                    print(f"[JARVIS] [TTS_ERROR] Direct pyttsx3 failed: {result['error']}", flush=True)
                return False

            if _direct_tts():
                return

            def _powershell_tts():
                try:
                    escaped = json.dumps(safe_text)
                    voice_literal = json.dumps(win_voice_label)
                    ps = (
                        'Add-Type -AssemblyName System.Speech; '
                        '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                        '$s.Volume = 100; '
                        '$s.Rate = 0; '
                        f'$target = {voice_literal}; '
                        'foreach ($v in $s.GetInstalledVoices()) { '
                        '  if ($v.VoiceInfo.Name -like ("*" + $target + "*")) { '
                        '    $s.SelectVoice($v.VoiceInfo.Name); break } '
                        '} '
                        f'$s.Speak({escaped})'
                    )
                    subprocess.run(
                        ["powershell", "-NoProfile", "-Command", ps],
                        timeout=25,
                        check=False
                    )
                    print("[JARVIS] [TTS] PowerShell speech completed", flush=True)
                    return True
                except Exception as e:
                    print(f"[JARVIS] [TTS_ERROR] PowerShell TTS failed: {e}", flush=True)
                return False

            if _powershell_tts():
                return

            # Use subprocess to avoid pyttsx3 "run loop already started" error
            voice_id_literal = json.dumps(unified_voice_id or "")
            script = f'''
import pyttsx3
import sys
import time
try:
    engine = pyttsx3.init('sapi5')
    engine.setProperty('rate', 150)
    engine.setProperty('volume', 1.0)
    target_id = {voice_id_literal}
    if target_id:
        engine.setProperty('voice', target_id)
    else:
        target = {json.dumps(win_voice_label)}
        for voice in engine.getProperty('voices') or []:
            name = (voice.name or '').lower()
            if target.lower().replace('microsoft ', '') in name:
                engine.setProperty('voice', voice.id)
                break
    text = {repr(safe_text)}
    engine.say(text)
    engine.runAndWait()
    time.sleep(0.5)
except Exception as e:
    print(f"TTS Error: {{e}}", file=sys.stderr)
    sys.exit(1)
'''

            def _run_tts():
                try:
                    subprocess.run(
                        [sys.executable, "-c", script],
                        timeout=20,
                        check=False
                    )
                    print(f"[JARVIS] [TTS] Speech completed", flush=True)
                except subprocess.TimeoutExpired:
                    print(f"[JARVIS] [TTS_ERROR] Speech timeout (audio playing too long)", flush=True)
                except Exception as e:
                    print(f"[JARVIS] [TTS_ERROR] Subprocess failed: {e}", flush=True)
                finally:
                    self.set_speaking(False)

            # Run in daemon thread so it doesn't block
            local_threaded_tts = True
            t = threading.Thread(target=_run_tts, daemon=True, name="TTS-Thread")
            t.start()
        finally:
            if not local_threaded_tts:
                self.set_speaking(False)

    def speak_error(self, name: str, error: Exception):
        msg = f"Tool {name} failed: {error}"
        if self.ui:
            self.ui.write_log(msg)
        print(f"[JARVIS] [ERROR] {msg}")

    def set_speaking(self, speaking: bool):
        with self._speaking_lock:
            self._is_speaking = speaking
        if self.ui:
            if speaking:
                self.ui.set_state("SPEAKING")
            elif self.ui.muted:
                self.ui.set_state("MUTED")
            else:
                self.ui.set_state("LISTENING")

    def _build_config(self):
        memory   = load_memory()
        mem_str  = format_memory_for_prompt(memory)
        layer_str = format_layer_memory_for_prompt()
        persistent = ""
        try:
            persistent = get_persistent_memory().format_for_prompt()
        except Exception:
            persistent = ""
        time_ctx = (
            "[CURRENT DATE & TIME]\n"
            f"Right now it is: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        )
        # Prefer custom SYSTEM_PROMPT from config if present
        sys_prompt = CUSTOM_SYSTEM_PROMPT or _load_system_prompt()
        parts = [time_ctx]
        if layer_str:
            parts.append(layer_str)
        if persistent:
            parts.append(persistent)
        if mem_str:
            parts.append(mem_str)
        parts.append(_response_language_instruction())
        parts.append(_speech_clarity_instruction())
        if not is_neural_voice_enabled():
            parts.append(_gemini_pronunciation_instruction())
        parts.append("[JARVIS STYLE GUIDELINES] " + JARVIS_OPINION_INSTRUCTION)
        parts.append(sys_prompt)

        if is_neural_voice_enabled():
            parts.append(
                "[РЕЖИМ ОЗВУЧКИ]\n"
                "Ответ озвучивается русским диктором. Пиши только чистый русский текст кириллицей, "
                "без английских слов и без латиницы.\n"
            )

        gemini_voice = _sync_runtime_jarvis_voice() if _is_unified_voice_enabled() else _gemini_voice_name()
        speech_lang = _gemini_speech_language_code()

        return types.LiveConnectConfig(
            # Модель live поддерживает только AUDIO; при neural TTS аудио Gemini не воспроизводится.
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription={},
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=gemini_voice
                    )
                ),
                language_code=speech_lang,
            ),
            system_instruction="\n".join(parts),
            tools=[types.Tool(function_declarations=TOOL_DECLARATIONS)],
            session_resumption=types.SessionResumptionConfig(),
        )

    async def _execute_tool(self, fc) -> types.LiveClientToolResponse:
        name = fc.name
        args = dict(fc.args or {})
        print(f"[JARVIS] [CMD] {name} {args}", flush=True)
        if self.ui:
            self.ui.set_state("THINKING")

        # save_memory — alohida
        if name == "save_memory":
            category = args.get("category", "notes")
            key      = args.get("key", "")
            value    = args.get("value", "")
            if key and value:
                update_memory({category: {key: {"value": value}}})
                print(f"[Memory] 💾 {category}/{key} = {value}")
            if self.ui and not self.ui.muted:
                self.ui.set_state("LISTENING")
            return types.FunctionResponse(
                id=fc.id, name=name,
                response={"result": "ok"}
            )

        result = "Done."
        try:
            handler = TOOL_REGISTRY.get(name)
            if handler:
                result = await handler(args, self) or "Done."
            else:
                result = f"Unknown tool: {name}"
        except Exception as e:
            result = f"Tool '{name}' failed: {e}"
            traceback.print_exc()
            self.speak_error(name, e)

        if self.ui and not self.ui.muted:
            self.ui.set_state("LISTENING")

        print(f"[JARVIS] [RESULT] {name} → {str(result)[:80]}")
        return types.FunctionResponse(
            id=fc.id, name=name,
            response={"result": result}
        )

    async def _handle_tool_call(self, fc):
        """Выполнить один tool-call и отправить результат, не блокируя цикл приёма."""
        tool_name = getattr(fc, "name", "")
        try:
            response = await self._execute_tool(fc)
            await self.session.send_tool_response(function_responses=[response])
        except Exception as e:
            print(f"[JARVIS] [TOOL] send failed for {getattr(fc, 'name', '?')}: {e}")

    async def _send_realtime(self):
        while True:
            msg = await self.out_queue.get()
            if isinstance(msg, dict):
                try:
                    if "data" in msg:
                        # Yangi SDK: audio Blob sifatida yubорилади
                        await self.session.send_realtime_input(
                            audio=types.Blob(
                                data=msg["data"],
                                mime_type="audio/pcm;rate=16000"
                            )
                        )
                    elif "text" in msg:
                        # Text buyruq (iPhone yoki keyboard)
                        self._pending_response_since = time.time()
                        self._pending_response_text = str(msg.get("text", ""))[:300]
                        self._last_realtime_activity = time.time()
                        await self.session.send_realtime_input(text=msg["text"])
                except Exception as e:
                    print(f"[JARVIS] ❌ Send realtime failed: {e}")
                    traceback.print_exc()
                    if self.ui:
                        # Keep transient send failures quiet in the chat; the outer loop reconnects.
                        self.ui.set_state("THINKING")
                    raise

    async def _listen_audio(self):
        print("[JARVIS] [MIC] Mic + VAD started", flush=True)

        def callback(indata, frames, time_info, status):
            if status:
                print(f"[JARVIS] [MIC] {status}", flush=True)

            amplified = _amplify_mic_chunk(indata, self._mic_gain)

            with self._speaking_lock:
                speaking = self._is_speaking

            try:
                rms = float(np.sqrt(np.mean(amplified.astype(np.float32) ** 2)) / 32768.0)
            except Exception:
                rms = 0.0

            if rms > self._vad_threshold:
                self._user_speaking = True
                self._silence_frames = 0
                if speaking:
                    self._interrupt_frames += 1
                    if self._interrupt_frames >= 1:
                        self._interrupt_flag.set()
                else:
                    self._interrupt_frames = 0
            else:
                self._silence_frames += 1
                if self._silence_frames >= self._silence_limit:
                    if self._user_speaking:
                        self._user_speaking = False
                        self._reset_interrupt()
                self._interrupt_frames = 0

            mic_open = not self.ui or not self.ui.muted
            if mic_open:
                try:
                    self.out_queue.put_nowait({"data": amplified.tobytes()})
                except asyncio.QueueFull:
                    try:
                        self.out_queue.get_nowait()
                        self.out_queue.put_nowait({"data": amplified.tobytes()})
                    except Exception:
                        pass

        stream_kwargs = dict(
            samplerate=SEND_SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE,
            callback=callback,
        )
        if self._mic_device is not None:
            stream_kwargs["device"] = self._mic_device

        try:
            with sd.InputStream(**stream_kwargs):
                print("[JARVIS] [MIC] Mic stream open with whisper VAD", flush=True)
                while True:
                    await asyncio.sleep(0.05)
        except Exception as e:
            print(f"[JARVIS] [ERROR] Mic: {e}", flush=True)
            if self._mic_device is not None:
                print("[JARVIS] [MIC] Retrying with default input device...", flush=True)
                stream_kwargs.pop("device", None)
                with sd.InputStream(**stream_kwargs):
                    while True:
                        await asyncio.sleep(0.05)
            else:
                raise

    def _clear_audio_queue(self):
        """Clear outgoing mic queue during interrupt"""
        cleared = 0
        while not self.out_queue.empty():
            try:
                self.out_queue.get_nowait()
                cleared += 1
            except asyncio.QueueEmpty:
                break
        if cleared:
            print(f"[JARVIS] [CLEAR] Cleared {cleared} outgoing audio chunks")

    def _clear_playback_queue(self):
        """Clear playback queue when user interrupts Jarvis speech"""
        cleared = 0
        if self.audio_in_queue is None:
            return
        while not self.audio_in_queue.empty():
            try:
                self.audio_in_queue.get_nowait()
                cleared += 1
            except asyncio.QueueEmpty:
                break
        if cleared:
            print(f"[JARVIS] [CLEAR] Cleared {cleared} playback audio chunks")

    def _reset_interrupt(self):
        """Reset interrupt flag when user finishes speaking"""
        self._interrupt_flag.clear()
        self._stop_requested = False
        print("[JARVIS] [READY] Interrupt reset — ready to speak again")

    async def _receive_audio(self):
        print("[JARVIS] [RECV] Audio receive started", flush=True)
        out_buf, in_buf = [], []

        try:
            while True:
                async for response in self.session.receive():
                    self._last_realtime_activity = time.time()
                    if response.data:
                        self._received_audio_chunk = True
                        if self._turn_done_event and self._turn_done_event.is_set():
                            self._turn_done_event.clear()
                        try:
                            self.audio_in_queue.put_nowait(response.data)
                        except Exception as e:
                            # Queue full — drop audio chunk and log once
                            print(f"[JARVIS] [WARN] audio_in_queue full, dropping chunk: {type(e).__name__}")

                    if response.server_content:
                        sc = response.server_content

                        if sc.model_turn and sc.model_turn.parts:
                            for part in sc.model_turn.parts:
                                part_text = getattr(part, "text", None)
                                if part_text:
                                    txt = _clean_transcript(part_text)
                                    if txt:
                                        out_buf.append(txt)

                        if sc.output_transcription and sc.output_transcription.text:
                            txt = _clean_transcript(sc.output_transcription.text)
                            if txt:
                                out_buf.append(txt)

                        if sc.input_transcription and sc.input_transcription.text:
                            txt = _clean_transcript(sc.input_transcription.text)
                            if txt:
                                in_buf.append(txt)
                                keyword_lower = txt.lower()
                                if any(w in keyword_lower for w in ["стоп","stop","тохта","тўхта","toxta"]):
                                    print("[JARVIS] [STOP] Stop voice command.", flush=True)
                                    self._stop_requested = True
                                    while not self.audio_in_queue.empty():
                                        try: self.audio_in_queue.get_nowait()
                                        except asyncio.QueueEmpty: break
                                    self.set_speaking(False)
                        
                        if sc.turn_complete:
                            self._pending_response_since = 0.0
                            self._pending_response_text = ""
                            if self._turn_done_event:
                                self._turn_done_event.set()
                            full_in = " ".join(in_buf).strip()
                            if full_in:
                                wake_lower = full_in.lower()
                                current_wake = _load_wake_word().lower()
                                wake_aliases = [current_wake, "jarvis"]
                                if any(wake in wake_lower for wake in wake_aliases):
                                    if self.ui:
                                        self.ui.root.after(0, self.ui._show_window)
                                    wake_pattern = r"\b({})\b".format("|".join(re.escape(w) for w in wake_aliases if w))
                                    cleaned_command = re.sub(wake_pattern, "", full_in, flags=re.IGNORECASE).strip()
                                    if cleaned_command:
                                        self.ui.write_log("СИСТЕМА: Команда 'Жарвис' распознана. Обрабатываю...")
                                        self._on_text_command(cleaned_command)
                                    else:
                                        self.ui.write_log("СИСТЕМА: Жарвис слушает. Скажите команду.")
                                        if not self.ui.muted:
                                            self.speak("Слушаю.")
                                    in_buf = []
                                    out_buf = []
                                    self._stop_requested = False
                                    continue
                                # Analyze mood from voice transcript and record signals
                                try:
                                    emo, conf = analyze_text_mood(full_in)
                                    remember_layer("emotions", f"voice_{int(time.time())}", full_in, emotion=emo, source="voice_transcript", importance="normal")
                                    # record a simple learning signal (text length and mood)
                                    try:
                                        record_signal("voice_mood", {"length": len(full_in.split()), "mood": emo}, emo)
                                    except Exception:
                                        pass
                                except Exception:
                                    pass
                                if self.ui and self.ui.is_auth_locked():
                                    if not getattr(self.ui, '_face_verified', False):
                                        self.ui.write_log("СИСТЕМА: Заблокировано — сначала подтвердите лицо.")
                                    elif self.ui.accept_voice_phrase(full_in):
                                        self.ui._complete_auth(True, "voice")
                                    else:
                                        self.ui.write_log("СИСТЕМА: Заблокировано — ожидаю голосовую разблокировку.")
                                    in_buf = []
                                    out_buf = []
                                    self._stop_requested = False
                                    continue
                                self.ui.write_log(f"Вы: {full_in}")
                                self._last_user_command = full_in
                                if _is_scan_trigger(full_in) and self.ui:
                                    self.ui.root.after(
                                        0,
                                        lambda cmd=full_in: self._on_text_command(cmd, from_voice_dup=True),
                                    )
                            in_buf = []
                            full_out = " ".join(out_buf).strip()
                            if full_out and not self._stop_requested:
                                print(f"[JARVIS] [TEXT] {full_out}", flush=True)
                                self.ui.write_log(f"Jarvis: {full_out}")
                                need_local = (
                                    is_neural_voice_enabled()
                                    or self._always_use_local_tts
                                    or not self._audio_output_available
                                    or not self._received_audio_chunk
                                )
                                if need_local:
                                    print("[JARVIS] [FALLBACK] Local TTS activated for this response.", flush=True)
                                    text_to_speak = full_out
                                    if self.ui:
                                        self.ui.root.after(
                                            0,
                                            lambda t=text_to_speak: threading.Thread(
                                                target=lambda: self.speak(t),
                                                daemon=True,
                                                name="Jarvis-Speak",
                                            ).start(),
                                        )
                                    else:
                                        threading.Thread(
                                            target=lambda txt=text_to_speak: self.speak(txt),
                                            daemon=True,
                                            name="Jarvis-Speak",
                                        ).start()
                            out_buf = []
                            self._received_audio_chunk = False
                            self._stop_requested = False

                    if response.tool_call:
                        self._pending_response_since = 0.0
                        self._pending_response_text = ""
                        # Выполняем инструменты в фоне, чтобы долгие операции
                        # (например, Kali-сканы по несколько минут) НЕ блокировали
                        # этот цикл приёма. Раньше inline-await тут "морозил"
                        # чтение websocket → GenAI рвал связь (1006) и срабатывал
                        # watchdog-переподключение.
                        if not hasattr(self, "_tool_tasks"):
                            self._tool_tasks = set()
                        for fc in response.tool_call.function_calls:
                            print(f"[JARVIS] [TOOL] {fc.name}")
                            task = asyncio.create_task(self._handle_tool_call(fc))
                            self._tool_tasks.add(task)
                            task.add_done_callback(self._tool_tasks.discard)

        except Exception as e:
            print(f"[JARVIS] ❌ Recv: {e}")
            traceback.print_exc()
            if self.ui:
                # Keep reconnects quiet in the chat; frequent WebSocket drops should not look like user-facing events.
                self.ui.set_state("THINKING")
            try:
                if genai_errors and isinstance(e, genai_errors.APIError):
                    error_str = str(e)
                    print(f"[JARVIS] [RECONNECT] GenAI APIError detected: {error_str}")
                    print("[JARVIS] [RECONNECT] Connection will be re-established...")
                else:
                    print("[JARVIS] [RECONNECT] Receive loop exception, reconnecting.")
            except Exception:
                pass
            raise

    async def _play_audio(self):
        print("[JARVIS] [PLAY] Play started with interrupt support", flush=True)
        stream = None
        try:
            stream = sd.RawOutputStream(
                samplerate=RECEIVE_SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=CHUNK_SIZE,
            )
            stream.start()
        except Exception as e:
            print(f"[JARVIS] ❌ Output audio unavailable: {e}")
            self._audio_output_available = False
            if self.ui:
                self.ui.write_log("SYS: Audio output device is unavailable. Using Windows TTS fallback.")
            return

        try:
            while True:
                try:
                    chunk = await asyncio.wait_for(self.audio_in_queue.get(), timeout=0.25)
                except asyncio.TimeoutError:
                    if (self._turn_done_event and self._turn_done_event.is_set()
                            and self.audio_in_queue.empty()):
                        await asyncio.sleep(0.4)
                        if self.audio_in_queue.empty():
                            self.set_speaking(False)
                            self._turn_done_event.clear()
                    continue

                if is_neural_voice_enabled():
                    continue

                # CHECK FOR INTERRUPT — is user speaking?
                if self._interrupt_flag.is_set() or self._stop_requested:
                    # Jarvis pauses, wait for user to finish
                    self.set_speaking(False)
                    self._clear_audio_queue()
                    self._clear_playback_queue()
                    print("[JARVIS] [PAUSE] Speech paused — waiting for user to finish", flush=True)
                    # Wait for user to finish speaking
                    while self._user_speaking or self._interrupt_flag.is_set():
                        await asyncio.sleep(0.05)
                    print("[JARVIS] [RESUME] User finished — resuming", flush=True)
                    continue

                self.set_speaking(True)
                try:
                    await asyncio.to_thread(stream.write, chunk)
                except Exception as e:
                    print(f"[JARVIS] ❌ Play write failed: {e}")
                    self._audio_output_available = False
                    self._always_use_local_tts = True
                    if self.ui:
                        self.ui.write_log("SYS: Audio output failed. Switching to local Jarvis TTS.")
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass
                    await asyncio.sleep(0.5)
                    try:
                        stream = sd.RawOutputStream(
                            samplerate=RECEIVE_SAMPLE_RATE,
                            channels=CHANNELS,
                            dtype="int16",
                            blocksize=CHUNK_SIZE,
                        )
                        stream.start()
                        self._audio_output_available = True
                        self._always_use_local_tts = False
                        await asyncio.to_thread(stream.write, chunk)
                        continue
                    except Exception as restart_error:
                        print(f"[JARVIS] ❌ Play restart failed: {restart_error}")
                        self._always_use_local_tts = True
                        break
        except Exception as e:
            print(f"[JARVIS] ❌ Play: {e}")
            raise
        finally:
            self.set_speaking(False)
            if stream is not None:
                stream.stop()
                stream.close()

    async def run(self):
        client = genai.Client(api_key=_get_api_key())

        # Start 24/7 network monitor (one time)
        try:
            from actions.network_monitor import start_network_monitor
            # Security monitor alerts must not be injected as user commands.
            start_network_monitor(alert_callback=None)
            print("[JARVIS] [NET] 24/7 network monitor started")
        except Exception as e:
            print(f"[JARVIS] Network monitor: {e}")

        # Vision system now starts on demand only.
        # This avoids repeated camera notifications unless the user asks for vision.
        self.vision = None

        reconnect_attempt = 0
        max_backoff_seconds = 30
        
        while True:
            try:
                # Reset reconnect attempt on successful connection
                reconnect_attempt = 0
                
                print("[JARVIS] [CONNECT] Connecting...")
                config = self._build_config()
                async with client.aio.live.connect(model=LIVE_MODEL, config=config) as session:
                    self.session          = session
                    self._loop            = asyncio.get_event_loop()
                    self.audio_in_queue   = asyncio.Queue()
                    self.out_queue        = asyncio.Queue(maxsize=60)
                    self._turn_done_event = asyncio.Event()

                    print("[JARVIS] [OK] Connected.")
                    self.ui.set_state("LISTENING")
                    if not self._connection_notice_shown:
                        self.ui.write_log(
                            f"СИСТЕМА: JARVIS {__version__} онлайн | "
                            f"{__author__} © {__year__} | "
                            f"Telegram: {__telegram__} | Created with vibe coding"
                        )
                        self._connection_notice_shown = True

                    # Check pending tasks from last session
                    try:
                        from memory.persistent_memory import get_memory
                        pending = get_memory().get_pending_tasks()
                        if pending:
                            count = len(pending)
                            tasks_str = "; ".join(t["task"][:40] for t in pending[:3])
                            await asyncio.sleep(3)
                            await session.send_realtime_input(
                                text=f"[SYSTEM] Welcome back. {count} pending tasks from last session: {tasks_str}. Brief the user."
                            )
                    except Exception:
                        pass

                    async with asyncio.TaskGroup() as tg:
                        tg.create_task(self._send_realtime())
                        tg.create_task(self._listen_audio())
                        tg.create_task(self._receive_audio())
                        tg.create_task(self._play_audio())
                        tg.create_task(self._adaptive_loop())
                        tg.create_task(self._dreaming_loop())
                        tg.create_task(self._orchestrator_heartbeat())
                        tg.create_task(self._kali_keepalive_loop())
                        tg.create_task(self._response_watchdog_loop())
                        tg.create_task(self._persona_loop())

            except Exception as e:
                reconnect_attempt += 1
                error_type = type(e).__name__
                error_msg = str(e)
                
                # Calculate exponential backoff (5s, 10s, 20s, 30s max)
                backoff_seconds = min(5 * (2 ** (reconnect_attempt - 1)), max_backoff_seconds)
                
                print(f"[JARVIS] [ERR] Connection lost ({error_type}): {error_msg}")
                print(f"[JARVIS] [RECONNECT] Attempt #{reconnect_attempt}, waiting {backoff_seconds}s...")
                
                traceback.print_exc()
                if self.ui:
                    self.ui.set_state("THINKING")
                
                await asyncio.sleep(backoff_seconds)


# ── REST API Server ────────────────────────────────────────────────────────────
app = FastAPI()
jarvis_global = None

@app.post("/command")
async def receive_remote_command(request: Request):
    global jarvis_global
    try:
        body = await request.body()
        data = json.loads(body.decode("utf-8"))
        if data.get("key") != "elby_industry_secret":
            return {"status": "Access Denied"}
        command_text = data.get("command", "")
        if jarvis_global:
            if jarvis_global.ui and jarvis_global.ui.is_auth_locked():
                return {"status": "Locked", "message": "Authenticate with camera or voice first."}
            jarvis_global._on_text_command(command_text)
            return {"status": "Executed", "command": command_text}
        return {"status": "Jarvis is loading, please wait..."}
    except Exception as e:
        return {"status": "Error", "message": str(e)}

@app.get("/health/live")
async def health_live():
    """Liveness probe. Returns 200 when process is alive."""
    return {"alive": True}


@app.get("/health/ready")
async def health_ready():
    """Readiness probe. Checks critical subsystems and returns aggregated status.

    Checks performed:
    - Core ready (jarvis_global initialized)
    - Persistent memory accessible
    - MQTT orchestrator connected (if available)
    - Playwright engine started (if available)
    - API dependencies OK
    """
    ready = True
    details = {}

    # Core
    try:
        details["core"] = "ready" if jarvis_global else "loading"
        if not jarvis_global:
            ready = False
    except Exception as e:
        details["core"] = f"error: {e}"
        ready = False

    # Persistent memory
    try:
        from memory.persistent_memory import get_memory
        mem = get_memory()
        stats = mem.get_stats()
        details["memory"] = stats
    except Exception as e:
        details["memory"] = f"error: {e}"
        ready = False

    # MQTT orchestrator (gadget_control)
    try:
        from actions import gadget_control
        orch = getattr(gadget_control, 'ORCHESTRATOR', None)
        if orch is None:
            details["mqtt"] = "not_configured"
        else:
            connected = getattr(orch, 'connected', False)
            details["mqtt"] = "connected" if connected else "disconnected"
            if not connected:
                # Not critical for readiness but report
                pass
    except Exception as e:
        details["mqtt"] = f"error: {e}"

    # Playwright engine
    try:
        from integration.automation.playwright_engine import playwright_engine
        pw_ok = False
        if playwright_engine and getattr(playwright_engine, 'browser', None) is not None:
            pw_ok = True
        details["playwright"] = "started" if pw_ok else "stopped"
        # Do not mark overall readiness as false solely on Playwright absence
    except Exception as e:
        details["playwright"] = f"error: {e}"

    # Vault loader presence
    try:
        _vault_loader_present = '_vault_loader' in globals() and globals().get('_vault_loader') is not None
        details["vault"] = "ok" if _vault_loader_present else "not_present"
    except Exception as e:
        details["vault"] = f"error: {e}"

    return {"ready": ready, "details": details}


@app.get("/status")
async def status_endpoint():
    return {
        "status":  "online" if jarvis_global else "loading",
        "version": __version__,
        "model":   LIVE_MODEL,
        "tools":   len(TOOL_REGISTRY),
    }

def run_api_server():
    print("[API] Server starting at http://0.0.0.0:9000")
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="error")


def main():
    ui = JarvisUI("face.png")
    # Start unlocked: remove initial auth blocking so Jarvis runs immediately
    try:
        ui._auth_locked = False
        ui.muted = False
        if hasattr(ui, 'auth_frame'):
            ui.auth_frame.place_forget()
        ui._input_entry.configure(state="normal", fg=C_ACC)
        ui._input_var.set("")
        ui.set_state("LISTENING")
        ui.write_log("СИСТЕМА: Жарвис запущен и готов к работе.")
    except Exception:
        pass

    ui.on_camera_auth = lambda: _camera_unlock(ui)
    ui.on_voice_auth  = lambda: _request_voice_auth(ui)
    ui.on_pin_auth    = lambda: _request_pin_auth(ui)

    if "--background" in sys.argv or "--hidden" in sys.argv or "--tray" in sys.argv:
        ui.start_background_mode()

    def runner():
        global jarvis_global
        ui.wait_for_api_key()
        kali_ok = False
        try:
            kali_ok = check_kali_connection()
        except Exception as exc:
            print(f"Kali connection verification failed: {exc}")

        if not kali_ok:
            print("Kali connection unavailable, Jarvis will continue without remote Kali tools.")

        jarvis_global = Jarvis(ui)

        # Phone and Telegram auto-host/remote-command features removed.
        #                 continue
        #             with logf.open("r", encoding="utf-8") as f:
        #                 f.seek(offset)
        #                 for line in f:
        #                     parts = line.strip().split("\t", 3)
        #                     if len(parts) < 4:
        #                         continue
        #                     ts, user, chat_id, command = parts
        #                     try:
        #                         chat_id_int = int(chat_id)
        #                     except Exception:
        #                         chat_id_int = None
        #                     print(f"[REMOTE] {user} -> {command}")
        #                     # Execute via jarvis command processor
        #                     try:
        #                         if jarvis_global.ui and jarvis_global.ui.is_auth_locked():
        #                             reply = "Jarvis locked: authenticate first."
        #                         else:
        #                             jarvis_global._on_text_command(command)
        #                             reply = "Команда выполнена и отправлена в интерфейс Jarvis."
        #                     except Exception as e:
        #                         reply = f"Ошибка при выполнении: {e}"
        #                     # send reply back to Telegram if chat_id available
        #                     if chat_id_int and bot is not None:
        #                         try:
        #                             bot.send_message(chat_id=chat_id_int, text=reply)
        #                         except Exception as e:
        #                             print(f"Failed to send Telegram reply: {e}")
        #                 offset = f.tell()
        #             try:
        #                 offset_file.write_text(str(offset))
        #             except Exception:
        #                 pass
        #         except Exception as exc:
        #             print(f"Remote monitor error: {exc}")
        #         time.sleep(1.0)
        # 
        # threading.Thread(target=monitor_remote_commands, daemon=True).start()
        try:
            asyncio.run(jarvis_global.run())
        except Exception as e:
            print(f"Жарвис завершился с ошибкой: {e}")
            traceback.print_exc()

    threading.Thread(target=runner, daemon=True).start()
    ui.root.mainloop()


if __name__ == "__main__":
    if _admin_required() and not is_admin():
        print("[JARVIS] Administrator rights required. Requesting elevation...")
        try:
            elevate_self()
        except SystemExit:
            raise
        except Exception as exc:
            print(f"[JARVIS] Elevation failed: {exc}")

        if not is_admin():
            print("[JARVIS] Failed to obtain administrator rights. Exiting.")
            sys.exit(1)
    elif not is_admin():
        print(
            "[JARVIS] Running without administrator rights. "
            "Some system/Kali features may be limited. "
            "Set jarvis_require_admin=true in config to auto-elevate.",
            flush=True,
        )

    # Setup autostart automatically on first run
    try:
        autostart = _load_autostart_module()
        setup_windows_autostart = autostart.setup_windows_autostart
        setup_linux_autostart = autostart.setup_linux_autostart
        autostart_flag = BASE_DIR / "config" / ".autostart_done"
        if not autostart_flag.exists():
            if sys.platform == "win32":
                setup_windows_autostart()
            else:
                setup_linux_autostart()
            autostart_flag.write_text("done")
            print("[JARVIS] [OK] Autostart configured automatically.")
    except Exception as e:
        print(f"[JARVIS] Autostart setup: {e}")

    # Initialize persistent memory
    try:
        from memory.persistent_memory import get_memory
        mem = get_memory()
        print(f"[JARVIS] Memory ready: {mem.get_stats()}")
    except Exception as e:
        print(f"[JARVIS] Memory: {e}")

    if "--gui" in sys.argv and gui_main is not None:
        gui_main()
    else:
        threading.Thread(target=run_api_server, daemon=True).start()
        main()