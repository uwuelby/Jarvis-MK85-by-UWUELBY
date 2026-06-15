"""
JARVIS MK37 - C2 Command & Control Server
"""

import asyncio
import socket
from typing import Dict, Callable
from ..config import C2_HOST, C2_PORT, C2_BUFFER_SIZE
from ..logger import logger
from ..memory import memory
from .protocol import protocol

class C2Server:
    """Token-authenticated Socket C2 Server"""
    
    def __init__(self, host: str = C2_HOST, port: int = C2_PORT):
        self.host = host
        self.port = port
        self.server = None
        self.clients: Dict[str, asyncio.StreamWriter] = {}
        self.command_handlers: Dict[str, Callable] = {}
    
    def register_handler(self, command: str, handler: Callable):
        """Register command handler"""
        self.command_handlers[command] = handler
        logger.system(f"Handler registered: {command}", "C2_SERVER")
    
    async def start(self):
        """Start C2 server"""
        try:
            self.server = await asyncio.start_server(
                self._handle_client,
                self.host,
                self.port
            )
            
            addr = self.server.sockets[0].getsockname()
            logger.system(f"C2 Server started on {addr[0]}:{addr[1]}", "C2_SERVER")
            
            async with self.server:
                await self.server.serve_forever()
        except Exception as e:
            logger.error(f"C2 Server startup failed", e)
    
    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming client connection"""
        client_addr = writer.get_extra_info('peername')
        client_id = f"{client_addr[0]}:{client_addr[1]}"
        
        logger.system(f"Client connected: {client_id}", "C2_SERVER")
        memory.log_connection(client_id, "CONNECT")
        
        try:
            while True:
                # Read encrypted message
                data = await reader.readexactly(C2_BUFFER_SIZE)
                if not data:
                    break
                
                try:
                    # Decrypt and parse message
                    message = protocol.decode(data)
                    
                    # Verify token
                    if not protocol.verify_token(message.get("token")):
                        response = protocol.create_response("error", "Invalid token")
                        writer.write(protocol.encode(response))
                        await writer.drain()
                        continue
                    
                    # Handle command
                    if message.get("type") == "command":
                        response = await self._execute_command(message)
                        writer.write(protocol.encode(response))
                        await writer.drain()
                    
                except Exception as e:
                    logger.error(f"Message decode failed", e)
                    error_response = protocol.create_response("error", str(e))
                    writer.write(protocol.encode(error_response))
                    await writer.drain()
        
        except asyncio.IncompleteReadError:
            pass
        except Exception as e:
            logger.error(f"Client handler error", e)
        finally:
            writer.close()
            await writer.wait_closed()
            logger.system(f"Client disconnected: {client_id}", "C2_SERVER")
            memory.log_connection(client_id, "DISCONNECT")
    
    async def _execute_command(self, message: Dict) -> Dict:
        """Execute received command"""
        command = message.get("command")
        args = message.get("args", {})
        
        logger.system(f"Command received: {command}", "C2_SERVER")
        
        if command not in self.command_handlers:
            return protocol.create_response("error", f"Unknown command: {command}")
        
        try:
            handler = self.command_handlers[command]
            result = await handler(**args) if asyncio.iscoroutinefunction(handler) else handler(**args)
            return protocol.create_response("success", result)
        except Exception as e:
            logger.error(f"Command execution failed", e)
            return protocol.create_response("error", str(e))
    
    async def broadcast_alert(self, alert_type: str, message: str, severity: str = "MEDIUM"):
        """Broadcast alert to all connected clients"""
        alert = protocol.create_alert(alert_type, message, severity)
        encoded = protocol.encode(alert)
        
        for client_id, writer in self.clients.items():
            try:
                writer.write(encoded)
                await writer.drain()
            except Exception as e:
                logger.error(f"Alert broadcast failed for {client_id}", e)
    
    async def stop(self):
        """Stop C2 server"""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            logger.system("C2 Server stopped", "C2_SERVER")

# Global instance
c2_server = C2Server()
