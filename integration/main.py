"""
JARVIS MK37 MASTER INTEGRATION - Main Entry Point
All systems coordinated asynchronously
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from .config import DEBUG, VERBOSE
from .logger import logger
from .memory import memory

# Import all systems
from networking import tor_scanner
from c2_system import c2_server
from c2_system.client import send_jarvis_command
from security import security_guard
from automation import playwright_engine, google_automation, github_automation
from host_manager import auto_host


class JarvisMasterIntegration:
    """Master coordinator for all JARVIS systems"""
    
    def __init__(self):
        self.running = False
        self.tasks = []
    
    async def initialize(self):
        """Initialize all systems"""
        logger.system("═══════════════════════════════════════════", "MASTER")
        logger.system("  JARVIS MK37 v3.0 - Master Integration", "MASTER")
        logger.system("═══════════════════════════════════════════", "MASTER")
        
        try:
            # Initialize Playwright
            await playwright_engine.start()
            logger.system("✅ Playwright engine online", "MASTER")
            
            # Initialize Auto-Host Manager
            if await auto_host.initialize():
                logger.system("✅ Auto-Host manager online (port 8888)", "MASTER")
            
            # Load memory
            pending = memory.get_pending_tasks()
            logger.system(f"✅ Memory loaded ({len(pending)} pending tasks)", "MASTER")
            logger.system("═══════════════════════════════════════════", "MASTER")
            logger.system("All systems initialized successfully!", "MASTER")
            logger.system("═══════════════════════════════════════════", "MASTER")
            
            return True
        
        except Exception as e:
            logger.error(f"Initialization failed", e)
            return False
    
    async def start(self):
        """Start all systems asynchronously"""
        self.running = True
        
        logger.system("Starting all systems...", "MASTER")
        
        try:
            # Create tasks for all subsystems
            logger.system("Creating C2 Server task...", "MASTER")
            task_c2 = asyncio.create_task(self._wrap_task(c2_server.start(), "C2_SERVER"))
            
            logger.system("Creating Security Guard task...", "MASTER")
            task_security = asyncio.create_task(self._wrap_task(security_guard.start(), "SECURITY_GUARD"))
            
            logger.system("Creating Tor Scanner task...", "MASTER")
            task_tor = asyncio.create_task(self._wrap_task(tor_scanner.continuous_rotation(), "TOR_SCANNER"))
            
            logger.system("Creating Auto-Host Server task...", "MASTER")
            task_host_server = asyncio.create_task(self._wrap_task(auto_host.start_server(), "HOST_SERVER"))
            
            logger.system("Creating QR Refresh task...", "MASTER")
            task_qr_refresh = asyncio.create_task(self._wrap_task(auto_host.qr_refresh_loop(60), "QR_REFRESH"))
            
            tasks = [task_c2, task_security, task_tor, task_host_server, task_qr_refresh]
            self.tasks = tasks
            logger.system(f"Started {len(tasks)} async tasks", "MASTER")
            
            # Wait for all tasks (they run forever) - don't fail if one errors
            await asyncio.gather(*tasks, return_exceptions=True)
        
        except KeyboardInterrupt:
            logger.system("Shutdown requested (KeyboardInterrupt)", "MASTER")
            await self.stop()
    
    async def _wrap_task(self, coro, task_name: str):
        """Wrap a coroutine to provide better error handling and logging"""
        try:
            logger.system(f"[{task_name}] Starting...", "MASTER")
            result = await coro
            logger.system(f"[{task_name}] Completed", "MASTER")
            return result
        except asyncio.CancelledError:
            logger.system(f"[{task_name}] Cancelled", "MASTER")
            raise
        except Exception as e:
            logger.error(f"[{task_name}] Error: {str(e)}", e)
    
    async def stop(self):
        """Gracefully shutdown all systems"""
        self.running = False
        logger.system("Initiating graceful shutdown...", "MASTER")
        
        try:
            # Cancel all tasks
            for task in self.tasks:
                task.cancel()
            
            # Wait for cancellation
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
            # Shutdown components
            await c2_server.stop()
            security_guard.stop()
            await auto_host.stop()
            await playwright_engine.stop()
            
            logger.system("All systems shutdown complete", "MASTER")
        
        except Exception as e:
            logger.error(f"Shutdown error", e)

# ══════════════════════════════════════════════════════════════════
# COMMAND HANDLERS (registered with C2 server)
# ══════════════════════════════════════════════════════════════════

async def handle_status_update(status: str) -> str:
    """Handle status update command"""
    memory.set("last_status", status)
    logger.system(f"Status update: {status}", "COMMAND")
    return f"Status updated: {status}"

async def handle_memory_query(query: str) -> dict:
    """Query memory"""
    if query == "tasks":
        return {"tasks": memory.get_pending_tasks()}
    elif query == "threats":
        return {"threats": memory.get_recent_threats()}
    elif query == "connections":
        return {"connections": memory.get_connections()}
    return {"error": "Unknown query"}

async def handle_google_create(first_name: str = "Jarvis", last_name: str = "MK37") -> dict:
    """Create Google account"""
    return await google_automation.create_account(
        first_name=first_name,
        last_name=last_name
    )

async def handle_github_create(email: str, password: str = None) -> dict:
    """Create GitHub account"""
    return await github_automation.create_account(email, password)

async def handle_tor_scan(target: str, ports: list = None) -> dict:
    """Scan target through Tor"""
    return await tor_scanner.scan_target(target, ports)

async def handle_add_task(task: str, priority: str = "normal") -> dict:
    """Add task to memory"""
    task_id = memory.add_task(task, priority)
    return {"task_id": task_id, "message": f"Task added: {task}"}

async def handle_device_connection(device_id: str):
    """Handle new device connection via Auto-Host"""
    logger.system(f"Device authenticated and connected: {device_id}", "MASTER")
    # Send welcome command or status update
    await send_jarvis_command("status_update", {"status": f"Device {device_id} connected"})

# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

async def main():
    """Main entry point"""
    
    print("[MAIN] Starting main() function...")
    logger.system("━━ MAIN() STARTING ━━", "MASTER")
    
    try:
        # Create master instance
        print("[MAIN] Creating JarvisMasterIntegration instance...")
        master = JarvisMasterIntegration()
        
        # Initialize systems
        print("[MAIN] Calling master.initialize()...")
        logger.system("Starting initialization...", "MASTER")
        if not await master.initialize():
            logger.system("Initialization failed, exiting", "MASTER")
            return
        
        print("[MAIN] Initialization successful. Registering handlers...")
        logger.system("Initialization complete. Registering command handlers...", "MASTER")
        
        # Register C2 command handlers
        c2_server.register_handler("status_update", handle_status_update)
        c2_server.register_handler("memory_query", handle_memory_query)
        c2_server.register_handler("google_create", handle_google_create)
        c2_server.register_handler("github_create", handle_github_create)
        c2_server.register_handler("tor_scan", handle_tor_scan)
        c2_server.register_handler("add_task", handle_add_task)
        
        logger.system(f"Registered {len(c2_server.command_handlers)} command handlers", "MASTER")
        
        # Register Auto-Host connection callback
        auto_host.register_connection_callback(handle_device_connection)
        logger.system("Auto-Host connection callback registered", "MASTER")
        
        # Register security threat handlers
        async def handle_network_threat(message: str, severity: str):
            logger.security(message, "NETWORK_THREAT", severity)
        
        security_guard.register_threat_handler("NETWORK_THREAT", handle_network_threat)
        
        print("[MAIN] All handlers registered. Starting systems...")
        logger.system("All handlers registered. Starting all systems...", "MASTER")
        
        # Start all systems
        await master.start()
    
    except Exception as e:
        print(f"[MAIN] ERROR: {str(e)}")
        import traceback
        print(traceback.format_exc())
        logger.error(f"[MAIN] Main function error: {str(e)}", e)

if __name__ == "__main__":
    print("""
╔════════════════════════════════════════════════════════════════╗
║           JARVIS MK37 V3.0 - Master Integration               ║
║                                                                ║
║  Systems:                                                      ║
║  • Auto-Host Server (QR code, token-based connection)         ║
║  • C2 Server & Client (Token-authenticated, encrypted)        ║
║  • 24/7 Security Guard (Voice + Telegram alerts)              ║
║  • Tor Network Scanner (IP rotation every 5s)                 ║
║  • Playwright Automation Engine (with stealth mode)           ║
║  • Google & GitHub Automation                                 ║
║  • Persistent Memory (JSON + task tracking)                   ║
║                                                                ║
║  Starting...                                                   ║
╚════════════════════════════════════════════════════════════════╝
    """)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown complete.")
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)
