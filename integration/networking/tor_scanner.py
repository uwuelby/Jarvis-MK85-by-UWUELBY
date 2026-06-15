"""
JARVIS MK37 - Tor Network Scanner with Stem
"""

import asyncio
try:
    from stem import Signal
    from stem.control import EventType, Controller
    STEM_AVAILABLE = True
except Exception:
    Signal = None
    EventType = None
    Controller = None
    STEM_AVAILABLE = False
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import List, Dict
from ..config import TOR_CONTROL_PORT, TOR_CONTROL_PASSWORD, TOR_SOCKS_PORT, TOR_ROTATION_INTERVAL
from ..logger import logger

class TorScanner:
    """Tor network scanner with automatic IP rotation"""
    
    def __init__(self):
        self.control_port = TOR_CONTROL_PORT
        self.socks_port = TOR_SOCKS_PORT
        self.password = TOR_CONTROL_PASSWORD
        self.current_ip = None
        self.session = self._setup_session()
    
    def _setup_session(self) -> requests.Session:
        """Setup Tor proxied requests session"""
        session = requests.Session()
        
        # Configure SOCKS5 proxy
        proxy = f"socks5h://localhost:{self.socks_port}"
        session.proxies = {
            'http': proxy,
            'https': proxy
        }
        
        # Retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    async def rotate_ip(self) -> str:
        """Request new Tor identity (NEWNYM signal)"""
        if not STEM_AVAILABLE:
            logger.error("Tor rotation unavailable: 'stem' is not installed (pip install stem)")
            return None
        try:
            with Controller.from_port(port=self.control_port) as controller:
                if self.password:
                    controller.authenticate(password=self.password)
                else:
                    controller.authenticate()
                
                controller.signal(Signal.NEWNYM)
                
                # Wait for circuit to establish
                await asyncio.sleep(5)
                
                new_ip = await self.get_current_ip()
                logger.system(f"[TOR] IP rotated to: {new_ip}", "TOR_SCANNER")
                return new_ip
        except Exception as e:
            logger.error(f"IP rotation failed", e)
            return None
    
    async def get_current_ip(self) -> str:
        """Get current Tor exit IP"""
        try:
            response = self.session.get('http://httpbin.org/ip', timeout=10)
            ip = response.json().get('origin', 'unknown')
            self.current_ip = ip
            return ip
        except Exception as e:
            logger.error(f"Failed to get Tor IP", e)
            return None
    
    async def scan_target(self, target: str, ports: List[int] = None) -> Dict:
        """Scan target through Tor"""
        if ports is None:
            ports = [80, 443, 8080, 9000]
        
        results = {
            "target": target,
            "ip": self.current_ip,
            "open_ports": [],
            "headers": {}
        }
        
        try:
            for port in ports:
                try:
                    url = f"http://{target}:{port}"
                    response = self.session.get(url, timeout=5)
                    results["open_ports"].append(port)
                    if response.status_code == 200:
                        results["headers"][port] = dict(response.headers)
                except Exception:
                    pass
        
        except Exception as e:
            logger.error(f"Scan failed for {target}", e)
        
        return results
    
    async def continuous_rotation(self, interval: int = TOR_ROTATION_INTERVAL):
        """Continuously rotate IP every N seconds"""
        logger.system("Started continuous IP rotation", "TOR_SCANNER")
        
        while True:
            try:
                await asyncio.sleep(interval)
                await self.rotate_ip()
            except Exception as e:
                logger.error(f"Rotation loop error", e)
                await asyncio.sleep(10)

# Global instance
tor_scanner = TorScanner()
