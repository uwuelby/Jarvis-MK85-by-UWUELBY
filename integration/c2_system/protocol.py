"""
JARVIS MK37 - C2 Communication Protocol
"""

import json
from typing import Dict, Any
from cryptography.fernet import Fernet
from ..config import C2_TOKEN

class C2Protocol:
    """Secure C2 command protocol"""
    
    def __init__(self, token: str = C2_TOKEN):
        self.token = token
        # Create cipher from token (32 base64-encoded bytes)
        key = self._derive_key(token)
        self.cipher = Fernet(key)
    
    def _derive_key(self, token: str) -> bytes:
        """Derive encryption key from token"""
        from base64 import b64encode
        import hashlib
        
        # SHA256 hash token and encode as base64
        hash_bytes = hashlib.sha256(token.encode()).digest()
        return b64encode(hash_bytes)
    
    def create_command(self, command: str, args: Dict[str, Any] = None) -> Dict:
        """Create signed command"""
        return {
            "type": "command",
            "command": command,
            "args": args or {},
            "token": self.token
        }
    
    def create_response(self, status: str, data: Any = None) -> Dict:
        """Create response"""
        return {
            "type": "response",
            "status": status,
            "data": data
        }
    
    def create_alert(self, alert_type: str, message: str, severity: str = "MEDIUM") -> Dict:
        """Create security alert"""
        return {
            "type": "alert",
            "alert_type": alert_type,
            "message": message,
            "severity": severity
        }
    
    def encode(self, message: Dict) -> bytes:
        """Encode and encrypt message"""
        json_str = json.dumps(message, ensure_ascii=False)
        encrypted = self.cipher.encrypt(json_str.encode())
        return encrypted
    
    def decode(self, data: bytes) -> Dict:
        """Decrypt and decode message"""
        try:
            decrypted = self.cipher.decrypt(data)
            message = json.loads(decrypted.decode())
            return message
        except Exception as e:
            raise ValueError(f"Decode failed: {e}")
    
    def verify_token(self, token: str) -> bool:
        """Verify client token"""
        return token == self.token

# Global protocol instance
protocol = C2Protocol()
