"""
JARVIS MK37 - Centralized Logging System
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from .config import LOG_SECURITY, LOG_SYSTEM, LOG_ERRORS, DEBUG

class JarvisLogger:
    """Unified logging system for all modules"""
    
    def __init__(self):
        self.security_logger = self._setup_logger("security", LOG_SECURITY)
        self.system_logger = self._setup_logger("system", LOG_SYSTEM)
        self.error_logger = self._setup_logger("errors", LOG_ERRORS)
    
    def _setup_logger(self, name: str, log_file: Path):
        """Setup a logger with file and console handlers"""
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG if DEBUG else logging.INFO)
        
        # File handler
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter(
            '[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    def security(self, message: str, threat_type: str = "INFO", severity: str = "LOW"):
        """Log security event"""
        msg = f"[{threat_type}|{severity}] {message}"
        self.security_logger.info(msg)
    
    def system(self, message: str, component: str = "SYSTEM"):
        """Log system event"""
        msg = f"[{component}] {message}"
        self.system_logger.info(msg)
    
    def error(self, message: str, exception: Exception = None):
        """Log error"""
        if exception:
            self.error_logger.error(f"{message} | {type(exception).__name__}: {exception}")
        else:
            self.error_logger.error(message)
    
    def debug(self, message: str, component: str = "DEBUG"):
        """Log debug message"""
        if DEBUG:
            msg = f"[{component}] {message}"
            self.system_logger.debug(msg)

# Global logger instance
logger = JarvisLogger()
