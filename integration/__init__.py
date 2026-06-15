"""
JARVIS MK37 Master-Integration Package
"""

from . import config
from . import logger as logger_module
from . import memory as memory_module
from . import networking
from . import c2_system
from . import automation
from . import security
from . import host_manager

# Re-export key instances
from .logger import logger
from .memory import memory
from .networking import tor_scanner
from .c2_system import c2_server, send_jarvis_command
from .automation import playwright_engine, google_automation, github_automation
from .security import security_guard
from .host_manager import auto_host

__version__ = "3.0"
__author__ = "JARVIS MK37"

__all__ = [
    'config',
    'logger',
    'memory',
    'tor_scanner',
    'c2_server',
    'send_jarvis_command',
    'playwright_engine',
    'google_automation',
    'github_automation',
    'security_guard',
    'auto_host'
]
