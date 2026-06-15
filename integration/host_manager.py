"""
JARVIS MK37 - Auto-Host Manager
Automatic server startup with IP detection, QR code generation, and token-based connection
"""

import asyncio
import socket
import random
import qrcode
import os
import time
import traceback
from io import StringIO
from typing import Optional, Callable
from pathlib import Path
from datetime import datetime
from .config import DEBUG
from .logger import logger
from .memory import memory

class AutoHostManager:
    """Automatic host manager for remote connections via QR code"""
    
    def __init__(self, port: int = 8888):
        self.port = port
        self.local_ip = None
        self.access_token = None
        self.server = None
        self.connected_clients = []
        self.connection_callback: Optional[Callable] = None
    
    def _get_local_ip(self) -> str:
        """Get local IP address for phone or LAN connections."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                return s.getsockname()[0]
        except Exception:
            try:
                return socket.gethostbyname(socket.gethostname())
            except Exception:
                return "127.0.0.1"
    
    def _generate_access_token(self) -> str:
        """Generate 4-digit random access token"""
        return ''.join([str(random.randint(0, 9)) for _ in range(4)])
    
    def _generate_qr_code(self, connection_string: str) -> str:
        """Generate QR code and return ASCII representation (compact)"""
        try:
            # Use QR matrix for precise module control and render each module as 4x4 chars
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=1,
                border=2,
            )
            qr.add_data(connection_string)
            qr.make(fit=True)

            matrix = qr.get_matrix()  # list of lists: True=black, False=white
            # Allow configurable scale via env var; default to 2 (smaller but readable)
            try:
                scale = int(os.environ.get("JARVIS_QR_SCALE", "1"))
            except Exception:
                scale = 1
            # Clamp scale to sensible range (smaller defaults)
            if scale < 1:
                scale = 1
            if scale > 4:
                scale = 4
            lines = []
            for row in matrix:
                # build one scaled row (horizontal expansion)
                scaled_row = []
                for module in row:
                    ch = '█' if module else ' '
                    scaled_row.append(ch * scale)
                line_str = ''.join(scaled_row)
                # repeat the same line 'scale' times for vertical expansion
                for _ in range(scale):
                    lines.append(line_str)

            ascii_qr = '\n'.join(lines)
            return ascii_qr
        except Exception as e:
            logger.error(f"QR code generation failed", e)
            return "QR code generation failed"
    
    def _save_qr_code_image(self, connection_string: str, filename: str = "connection_qr.png"):
        """Save QR code as PNG image"""
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_H,
                box_size=10,
                border=4,
            )
            qr.add_data(connection_string)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            filepath = Path(__file__).parent.parent / filename
            img.save(filepath)
            logger.system(f"QR code image saved: {filepath}", "HOST_MANAGER")
            return str(filepath)
        except Exception as e:
            logger.error(f"QR image save failed", e)
            return None
    
    async def initialize(self):
        """Initialize auto-host manager"""
        try:
            # Get local IP
            self.local_ip = self._get_local_ip()
            logger.system(f"Local IP detected: {self.local_ip}", "HOST_MANAGER")
            
            # Generate access token
            self.access_token = self._generate_access_token()
            logger.system(f"Access Token generated: {self.access_token}", "HOST_MANAGER")
            
            # Create connection string - use standard http:// for iPhone QR compatibility
            connection_string = f"http://{self.local_ip}:{self.port}?token={self.access_token}"
            
            # Generate QR code
            ascii_qr = self._generate_qr_code(connection_string)
            
            # Save QR code image
            self._save_qr_code_image(connection_string)
            
            # Display startup information
            self._display_startup_info(ascii_qr)
            
            # Save to memory
            memory.set("host_info", {
                "local_ip": self.local_ip,
                "port": self.port,
                "access_token": self.access_token,
                "connection_string": connection_string
            })
            
            return True
        except Exception as e:
            logger.error(f"Host manager initialization failed", e)
            return False
    
    def _display_startup_info(self, ascii_qr: str):
        """Display startup information in terminal"""
        border = "═" * 60
        print(f"\n{border}")
        print(f"║ {'JARVIS MK37 - AUTO HOST':^58}║")
        print(border)
        print(f"║ [NET] Server:  {self.local_ip}:{self.port:<42}║")
        print(f"║ [KEY] Token:   {self.access_token:<50}║")
        print(border)
        print(f"║ [QR] SCAN QR CODE:                                  ║")
        print(f"║                                                    ║")
        
        # Print compact ASCII QR code
        for line in ascii_qr.split("\n"):
            if line.strip():
                # Center the QR code line
                padding = (56 - len(line)) // 2
                print(f"║{' ' * padding}{line}{' ' * (56 - len(line) - padding)}║")
        
        print(f"║                                                    ║")
        print(f"║ Connect: python host_client.py {self.local_ip} 8888 {self.access_token}║")
        print(border + "\n")
    
    async def start_server(self):
        """Start async server listening for connections"""
        try:
            print(f"[HOST_SERVER] Starting server on 0.0.0.0:{self.port}...", flush=True)
            logger.system(f"Starting Auto-Host server on 0.0.0.0:{self.port}...", "HOST_MANAGER")
            
            # Bind to 0.0.0.0 to accept connections from any interface
            print(f"[HOST_SERVER] Calling asyncio.start_server()...", flush=True)
            self.server = await asyncio.start_server(
                self._handle_client,
                "0.0.0.0",  # Listen on all interfaces
                self.port
            )
            
            print(f"[HOST_SERVER] Server created successfully!", flush=True)
            logger.system(f"✅ Auto-Host server started on 0.0.0.0:{self.port} (accessible via {self.local_ip}:{self.port})", "HOST_MANAGER")
            
            print(f"[HOST_SERVER] Entering serve_forever()...", flush=True)
            async with self.server:
                await self.server.serve_forever()
        
        except OSError as e:
            print(f"[HOST_SERVER] OSError: {e}", flush=True)
            if hasattr(e, 'winerror') and e.winerror == 10048:  # Address already in use
                logger.error(f"Port {self.port} already in use. Try another port.", e)
            else:
                logger.error(f"Server startup failed: {str(e)}", e)
        except Exception as e:
            print(f"[HOST_SERVER] Exception: {e}", flush=True)
            logger.error(f"Server startup failed: {str(e)}", e)
    
    async def qr_refresh_loop(self, interval: int = 60):
        """Periodically refresh and display QR code"""
        print("\n" + "═" * 60)
        print("🔄 QR Code refreshes every 1 minute".center(60))
        print("═" * 60 + "\n")
        
        while True:
            try:
                await asyncio.sleep(interval)
                
                # Regenerate QR code
                connection_string = f"jarvis://{self.local_ip}:{self.port}?token={self.access_token}"
                ascii_qr = self._generate_qr_code(connection_string)
                
                # Display refreshed QR code with timestamp
                timestamp = datetime.now().strftime("%H:%M:%S")
                
                border = "═" * 60
                print(f"\n{border}")
                print(f"🔄 QR CODE REFRESHED [{timestamp}]".center(60))
                print(border)
                
                for line in ascii_qr.split("\n"):
                    if line.strip():
                        padding = (56 - len(line)) // 2
                        print(f"{' ' * padding}{line}")
                
                print()
                print(f"python host_client.py {self.local_ip} 8888 {self.access_token}".center(60))
                print(border + "\n")
            
            except Exception as e:
                logger.error(f"QR refresh loop error", e)
                await asyncio.sleep(interval)
    
    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming client connection"""
        client_addr = writer.get_extra_info('peername')
        client_id = f"{client_addr[0]}:{client_addr[1]}"
        
        try:
            # Receive token from client
            token_data = await asyncio.wait_for(reader.read(100), timeout=5)
            received_token = token_data.decode().strip()
            
            # Verify token
            if received_token != self.access_token:
                logger.security(f"Invalid token from {client_id}: {received_token}", 
                               "INVALID_TOKEN", "MEDIUM")
                writer.write(b"INVALID_TOKEN")
                await writer.drain()
                writer.close()
                await writer.wait_closed()
                return
            
            # Token verified - client connected
            logger.system(f"Device connected: {client_id} (Token verified)", "HOST_MANAGER")
            print(f"\n✅ Device Connected: {client_id}")
            print(f"   Access Token: {received_token}\n")
            
            # Add to connected clients
            self.connected_clients.append({
                "id": client_id,
                "address": client_addr,
                "connected_at": asyncio.get_event_loop().time()
            })
            
            # Save connection to memory
            memory.log_connection(client_id, "HOST_CONNECTED", f"Token verified")
            
            # Send confirmation
            welcome_msg = f"Welcome to JARVIS MK37! Connected as {client_id}".encode()
            writer.write(welcome_msg)
            await writer.drain()
            
            # Call connection callback
            if self.connection_callback:
                if asyncio.iscoroutinefunction(self.connection_callback):
                    await self.connection_callback(client_id)
                else:
                    self.connection_callback(client_id)
            
            # Keep connection alive and process commands
            while True:
                data = await asyncio.wait_for(reader.read(1024), timeout=30)
                if not data:
                    break

                command = data.decode(errors="ignore").strip()
                if not command:
                    continue

                logger.debug(f"Command from {client_id}: {command}", "HOST_MANAGER")
                log_path = Path(__file__).resolve().parent.parent / "remote_commands.log"
                try:
                    with log_path.open("a", encoding="utf-8") as log_file:
                        log_file.write(f"{time.time()}\tHOST_CLIENT\t0\t{command}\n")
                except Exception as log_err:
                    logger.error(f"Failed to write remote command log: {log_err}", log_err)

                response = f"Jarvis command queued: {command}\n".encode()
                writer.write(response)
                await writer.drain()

                if command.lower() in {"quit", "exit", "disconnect"}:
                    break
        
        except asyncio.TimeoutError:
            logger.error(f"Connection timeout from {client_id}")
        except Exception as e:
            logger.error(f"Client handler error for {client_id}", e)
        finally:
            writer.close()
            await writer.wait_closed()
            
            # Remove from connected clients
            self.connected_clients = [c for c in self.connected_clients if c["id"] != client_id]
            logger.system(f"Device disconnected: {client_id}", "HOST_MANAGER")
    
    def register_connection_callback(self, callback: Callable):
        """Register callback for when device connects"""
        self.connection_callback = callback
        logger.system(f"Connection callback registered", "HOST_MANAGER")
    
    def get_connection_string(self) -> str:
        """Get connection string for sharing"""
        if self.local_ip and self.access_token:
            return f"http://{self.local_ip}:{self.port}?token={self.access_token}"
        return None
    
    def get_status(self) -> dict:
        """Get current status"""
        return {
            "local_ip": self.local_ip,
            "port": self.port,
            "access_token": self.access_token,
            "connected_clients": len(self.connected_clients),
            "clients": self.connected_clients
        }
    
    async def stop(self):
        """Stop auto-host server"""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            logger.system("Auto-Host server stopped", "HOST_MANAGER")

# Global instance
auto_host = AutoHostManager()
