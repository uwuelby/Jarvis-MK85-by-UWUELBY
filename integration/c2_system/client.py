"""
JARVIS MK37 - C2 Lightweight Client for Remote Control
"""

import asyncio
import socket
from typing import Dict, Any
from ..config import C2_HOST, C2_PORT, C2_TOKEN, C2_BUFFER_SIZE
from ..logger import logger
from .protocol import protocol

class C2Client:
    """Lightweight C2 client for remote command sending"""
    
    def __init__(self, host: str = C2_HOST, port: int = C2_PORT, token: str = C2_TOKEN):
        self.host = host
        self.port = port
        self.token = token
    
    async def send_command(self, command: str, args: Dict[str, Any] = None) -> Dict:
        """Send command to C2 server"""
        try:
            reader, writer = await asyncio.open_connection(self.host, self.port)
            
            # Create and send command
            cmd_message = protocol.create_command(command, args)
            encoded = protocol.encode(cmd_message)
            
            writer.write(encoded)
            await writer.drain()
            
            # Receive response
            data = await reader.readexactly(C2_BUFFER_SIZE)
            response = protocol.decode(data)
            
            writer.close()
            await writer.wait_closed()
            
            logger.system(f"Command sent: {command} | Response: {response.get('status')}", "C2_CLIENT")
            return response
        
        except Exception as e:
            logger.error(f"Command send failed", e)
            return protocol.create_response("error", str(e))
    
    async def send_alert_message(self, message: str):
        """Send alert message to server"""
        return await self.send_command("alert_message", {"message": message})
    
    async def send_status(self, status: str):
        """Send status update"""
        return await self.send_command("status_update", {"status": status})

# Convenience functions
async def send_jarvis_command(command: str, args: Dict[str, Any] = None) -> Dict:
    """Quick command sender"""
    client = C2Client()
    return await client.send_command(command, args)

# For phone/remote: HTTP endpoint instead of raw socket
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Jarvis C2 Client API")

class CommandRequest(BaseModel):
    command: str
    args: Dict[str, Any] = {}

@app.post("/execute")
async def execute_command(req: CommandRequest):
    """HTTP endpoint for remote command execution"""
    try:
        result = await send_jarvis_command(req.command, req.args)
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/status")
async def get_status():
    """Get server status"""
    return {"status": "online", "version": "3.0"}

# Run HTTP server for phone access:
# uvicorn integration.c2_system.client:app --host 0.0.0.0 --port 8000
