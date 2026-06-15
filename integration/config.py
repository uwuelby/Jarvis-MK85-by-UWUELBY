"""
JARVIS MK37 Master-Integration - Global Configuration
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ══════════ Paths ══════════
BASE_DIR = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = BASE_DIR / "integration"
LOGS_DIR = INTEGRATION_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# ══════════ Logging Files ══════════
LOG_SECURITY = LOGS_DIR / "security.log"
LOG_SYSTEM = LOGS_DIR / "system.log"
LOG_ERRORS = LOGS_DIR / "errors.log"

# ══════════ C2 Server Configuration ══════════
C2_HOST = os.getenv("C2_HOST", "0.0.0.0")
C2_PORT = int(os.getenv("C2_PORT", "9999"))
C2_TOKEN = os.getenv("C2_TOKEN", "jarvis_mk37_secret_token_2026")
C2_BUFFER_SIZE = 4096

# ══════════ Tor Configuration ══════════
TOR_CONTROL_PORT = int(os.getenv("TOR_CONTROL_PORT", "9051"))
TOR_SOCKS_PORT = int(os.getenv("TOR_SOCKS_PORT", "9050"))
TOR_CONTROL_PASSWORD = os.getenv("TOR_CONTROL_PASSWORD", "")
TOR_ROTATION_INTERVAL = int(os.getenv("TOR_ROTATION_INTERVAL", "60"))  # New IP every N seconds

# ══════════ Security Guard Configuration ══════════
GUARD_CHECK_INTERVAL = 10  # Check every 10 seconds
VOICE_ALERT_ENABLED = True
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ══════════ Automation Configuration ══════════
PLAYWRIGHT_HEADLESS = os.getenv("PLAYWRIGHT_HEADLESS", "true").lower() == "true"
GOOGLE_AUTOMATION_ENABLED = os.getenv("GOOGLE_AUTOMATION_ENABLED", "false").lower() == "true"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# ══════════ Memory Configuration ══════════
MEMORY_FILE = INTEGRATION_DIR / "memory.json"

# ══════════ Debug Mode ══════════
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
VERBOSE = os.getenv("VERBOSE", "false").lower() == "true"
