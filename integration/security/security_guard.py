"""
JARVIS MK37 - Security Guard: 24/7 Monitoring + Voice/Text Alerts
"""

import asyncio
import pyttsx3
from typing import Callable, Optional
from ..config import GUARD_CHECK_INTERVAL, VOICE_ALERT_ENABLED, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from ..logger import logger
from ..memory import memory
from ..c2_system import c2_server

class SecurityGuard:
    """24/7 security monitoring system with multi-channel alerts"""
    
    def __init__(self):
        self.running = False
        self.check_interval = GUARD_CHECK_INTERVAL
        self.voice_enabled = VOICE_ALERT_ENABLED
        self.telegram_enabled = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
        
        # Initialize text-to-speech
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', 150)
        
        # Custom threat handlers
        self.threat_handlers = {}
    
    def register_threat_handler(self, threat_type: str, handler: Callable):
        """Register custom threat handler"""
        self.threat_handlers[threat_type] = handler
        logger.system(f"Threat handler registered: {threat_type}", "SECURITY_GUARD")
    
    async def start(self):
        """Start security monitoring"""
        self.running = True
        logger.system("Security Guard started - 24/7 monitoring active", "SECURITY_GUARD")
        
        try:
            while self.running:
                await asyncio.sleep(self.check_interval)
                await self._monitor_cycle()
        except Exception as e:
            logger.error(f"Guard loop error", e)
            self.running = False
    
    async def _monitor_cycle(self):
        """Single monitoring cycle"""
        try:
            # Check network threats
            await self._check_network_threats()
            
            # Check system health
            await self._check_system_health()
            
            # Check pending alerts
            await self._process_pending_alerts()
        
        except Exception as e:
            logger.error(f"Monitor cycle failed", e)
    
    async def _check_network_threats(self):
        """Monitor network for threats"""
        # This can integrate with network_monitor.py
        network_state = memory.get_network_state()
        
        # Example threat detection
        if network_state.get("suspicious_activity"):
            await self._handle_threat(
                threat_type="NETWORK_ANOMALY",
                message="Suspicious network activity detected!",
                severity="HIGH"
            )
    
    async def _check_system_health(self):
        """Monitor system health"""
        # Can check CPU, memory, disk, etc.
        pass
    
    async def _process_pending_alerts(self):
        """Process any pending security alerts"""
        recent_threats = memory.get_recent_threats(5)
        
        for threat in recent_threats:
            if threat.get("severity") in ["HIGH", "CRITICAL"]:
                await self._handle_threat(
                    threat_type=threat["type"],
                    message=threat["details"],
                    severity=threat["severity"]
                )
    
    async def _handle_threat(self, threat_type: str, message: str, severity: str = "MEDIUM"):
        """Handle security threat with alerts"""
        
        # Voice alert
        if self.voice_enabled:
            await self._voice_alert(message)
        
        # Log threat
        memory.log_threat(threat_type, message, severity)
        
        # C2 broadcast
        await c2_server.broadcast_alert(threat_type, message, severity)
        
        # Telegram alert
        if self.telegram_enabled:
            await self._telegram_alert(threat_type, message, severity)
        
        # Custom handler
        if threat_type in self.threat_handlers:
            handler = self.threat_handlers[threat_type]
            if asyncio.iscoroutinefunction(handler):
                await handler(message, severity)
            else:
                handler(message, severity)
    
    async def _voice_alert(self, message: str):
        """Voice alert using pyttsx3"""
        try:
            alert_message = f"Alert! {message}"
            logger.system(f"[VOICE] {alert_message}", "SECURITY_GUARD")
            
            # Run TTS in executor to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self.engine.say, alert_message)
            await loop.run_in_executor(None, self.engine.runAndWait)
        
        except Exception as e:
            logger.error(f"Voice alert failed", e)
    
    async def _telegram_alert(self, threat_type: str, message: str, severity: str):
        """Send alert via Telegram"""
        try:
            from telegram import Bot
            
            bot = Bot(token=TELEGRAM_BOT_TOKEN)
            alert_text = f"🚨 [{severity}] {threat_type}\n\n{message}"
            
            await bot.send_message(
                chat_id=TELEGRAM_CHAT_ID,
                text=alert_text
            )
            logger.system(f"Telegram alert sent", "SECURITY_GUARD")
        
        except Exception as e:
            logger.error(f"Telegram alert failed", e)
    
    def stop(self):
        """Stop security monitoring"""
        self.running = False
        logger.system("Security Guard stopped", "SECURITY_GUARD")

# Global instance
security_guard = SecurityGuard()
