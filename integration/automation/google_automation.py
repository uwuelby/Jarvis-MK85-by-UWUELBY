"""
JARVIS MK37 - Google Account Automation
"""

import asyncio
import random
import string
from typing import Dict, Optional
from ..config import GOOGLE_AUTOMATION_ENABLED
from ..logger import logger
from ..memory import memory
from .playwright_engine import playwright_engine

class GoogleAutomation:
    """Google account creation and automation"""
    
    def __init__(self):
        self.enabled = GOOGLE_AUTOMATION_ENABLED
    
    def _generate_random_email_part(self) -> str:
        """Generate random email username"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=12))
    
    async def create_account(self, password: Optional[str] = None, first_name: str = "Jarvis", 
                            last_name: str = "MK37") -> Dict:
        """Create Google account"""
        
        if not self.enabled:
            logger.system("Google automation disabled", "GOOGLE_AUTO")
            return {"status": "disabled", "message": "Google automation is disabled"}
        
        try:
            await playwright_engine.start()
            page = await playwright_engine.create_page()
            
            if not page:
                return {"status": "error", "message": "Failed to create page"}
            
            # Navigate to Google signup
            await playwright_engine.navigate(page, "https://accounts.google.com/signup")
            await asyncio.sleep(2)
            
            # Generate email
            email_username = self._generate_random_email_part()
            email = f"{email_username}@gmail.com"
            
            # Fill form
            await playwright_engine.fill_text(page, "input[name='firstName']", first_name)
            await asyncio.sleep(0.5)
            await playwright_engine.fill_text(page, "input[name='lastName']", last_name)
            await asyncio.sleep(0.5)
            await playwright_engine.fill_text(page, "input[name='username']", email_username)
            await asyncio.sleep(2)
            
            # Click Next
            await playwright_engine.click(page, "button[type='button']")
            await asyncio.sleep(3)
            
            # Fill password if provided
            if password:
                await playwright_engine.fill_text(page, "input[type='password']", password)
            
            result = {
                "status": "success",
                "email": email,
                "password": password or "auto-generated",
                "first_name": first_name,
                "last_name": last_name
            }
            
            logger.system(f"Google account created: {email}", "GOOGLE_AUTO")
            memory.log_automation("google_account_create", f"Email: {email}", "success")
            
            await playwright_engine.close_page(page)
            return result
        
        except Exception as e:
            logger.error(f"Google account creation failed", e)
            memory.log_automation("google_account_create", str(e), "error")
            return {"status": "error", "message": str(e)}
    
    async def login(self, email: str, password: str) -> bool:
        """Login to Google account"""
        try:
            await playwright_engine.start()
            page = await playwright_engine.create_page()
            
            if not page:
                return False
            
            # Navigate to login
            await playwright_engine.navigate(page, "https://accounts.google.com/login")
            await asyncio.sleep(2)
            
            # Fill credentials
            await playwright_engine.fill_text(page, "input[type='email']", email)
            await asyncio.sleep(1)
            await playwright_engine.click(page, "button[type='button']")
            await asyncio.sleep(2)
            
            await playwright_engine.fill_text(page, "input[type='password']", password)
            await asyncio.sleep(1)
            await playwright_engine.click(page, "button[type='button']")
            await asyncio.sleep(3)
            
            logger.system(f"Google login successful: {email}", "GOOGLE_AUTO")
            memory.log_automation("google_login", f"Email: {email}", "success")
            
            await playwright_engine.close_page(page)
            return True
        
        except Exception as e:
            logger.error(f"Google login failed", e)
            memory.log_automation("google_login", str(e), "error")
            return False

# Global instance
google_automation = GoogleAutomation()
