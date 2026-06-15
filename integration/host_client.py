"""
JARVIS Auto-Host Client
Connect to JARVIS via QR code token and send commands
Usage:
    python host_client.py 192.168.1.5 8888 5729
    python host_client.py --qr "jarvis://192.168.1.5:8888?token=5729"
"""

import asyncio
import sys
import argparse
from urllib.parse import urlparse, parse_qs


class AutoHostClient:
    """Client for connecting to JARVIS Auto-Host server"""
    
    def __init__(self, host: str, port: int, token: str):
        self.host = host
        self.port = port
        self.token = token
        self.reader = None
        self.writer = None
    
    async def connect(self) -> bool:
        """Connect to JARVIS Auto-Host server"""
        try:
            print(f"[*] Connecting to {self.host}:{self.port}...")
            self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
            
            # Send token
            print(f"[*] Sending token: {self.token}...")
            self.writer.write(self.token.encode())
            await self.writer.drain()
            
            # Wait for response
            response = await asyncio.wait_for(self.reader.read(1024), timeout=5)
            response_msg = response.decode()
            
            if response_msg == "INVALID_TOKEN":
                print("❌ Authentication failed: Invalid token")
                return False
            
            print(f"✅ Connected! Response: {response_msg}")
            return True
        
        except asyncio.TimeoutError:
            print("❌ Connection timeout")
            return False
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return False
    
    async def send_command(self, command: str) -> str:
        """Send command to JARVIS"""
        if not self.writer:
            print("❌ Not connected")
            return None
        
        try:
            self.writer.write(command.encode())
            await self.writer.drain()
            
            response = await asyncio.wait_for(self.reader.read(4096), timeout=10)
            return response.decode()
        
        except Exception as e:
            print(f"❌ Command error: {e}")
            return None
    
    async def interactive_shell(self):
        """Interactive command shell"""
        print("\n" + "=" * 60)
        print("JARVIS Auto-Host Interactive Shell")
        print("Type 'help' for commands, 'quit' to exit")
        print("=" * 60 + "\n")
        
        while True:
            try:
                cmd = input("> ").strip()
                
                if cmd.lower() == "quit" or cmd.lower() == "exit":
                    print("\nDisconnecting...")
                    break
                
                if cmd.lower() == "help":
                    self._print_help()
                    continue
                
                if not cmd:
                    continue
                
                response = await self.send_command(cmd)
                if response:
                    print(f"Response: {response}\n")
            
            except KeyboardInterrupt:
                print("\n\nDisconnecting...")
                break
            except Exception as e:
                print(f"Error: {e}\n")
    
    def _print_help(self):
        """Print help message"""
        print("""
Available commands:
  status              - Get JARVIS status
  memory <query>      - Query memory (tasks, threats, connections)
  add_task <name>     - Add new task
  scan <target>       - Scan target through Tor
  google              - Create Google account
  github <email>      - Create GitHub account
  help                - Show this help
  quit                - Exit shell
        """)
    
    async def disconnect(self):
        """Disconnect from server"""
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
            print("Disconnected")


def parse_qr_string(qr_string: str) -> tuple:
    """Parse QR code string format: jarvis://host:port?token=xxxx"""
    try:
        parsed = urlparse(qr_string)
        
        if parsed.scheme != "jarvis":
            raise ValueError("Invalid scheme, must be 'jarvis://'")
        
        # Parse host:port
        netloc = parsed.netloc
        if ':' not in netloc:
            raise ValueError("Missing port in QR string")
        
        host, port_str = netloc.rsplit(':', 1)
        port = int(port_str)
        
        # Parse token
        query_params = parse_qs(parsed.query)
        if 'token' not in query_params:
            raise ValueError("Missing token parameter")
        
        token = query_params['token'][0]
        
        return host, port, token
    
    except Exception as e:
        raise ValueError(f"Failed to parse QR string: {e}")


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="JARVIS Auto-Host Client - Connect via QR code"
    )
    
    # Method 1: QR string
    parser.add_argument(
        "--qr",
        type=str,
        help="QR code string (jarvis://host:port?token=xxxx)"
    )
    
    # Method 2: Individual parameters
    parser.add_argument("host", nargs="?", help="JARVIS server host/IP")
    parser.add_argument("port", nargs="?", type=int, help="JARVIS server port")
    parser.add_argument("token", nargs="?", help="Access token (4 digits)")
    
    args = parser.parse_args()
    
    # Parse connection parameters
    if args.qr:
        try:
            host, port, token = parse_qr_string(args.qr)
            print(f"[*] Parsed from QR: {host}:{port} (token: {token})")
        except ValueError as e:
            print(f"❌ Error: {e}")
            sys.exit(1)
    
    elif args.host and args.port and args.token:
        host = args.host
        port = args.port
        token = args.token
    
    else:
        parser.print_help()
        sys.exit(1)
    
    # Create and connect client
    client = AutoHostClient(host, port, token)
    
    if not await client.connect():
        sys.exit(1)
    
    # Start interactive shell
    try:
        await client.interactive_shell()
    finally:
        await client.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        sys.exit(1)
