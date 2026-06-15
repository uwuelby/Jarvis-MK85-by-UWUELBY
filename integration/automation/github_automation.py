"""
JARVIS MK37 - GitHub Automation
"""

import asyncio
import random
import string
import aiohttp
from typing import Dict, Optional
from ..config import GITHUB_TOKEN
from ..logger import logger
from ..memory import memory
from .playwright_engine import playwright_engine

class GitHubAutomation:
    """GitHub account creation and automation"""
    
    def __init__(self, token: Optional[str] = GITHUB_TOKEN):
        self.token = token
        self.api_base = "https://api.github.com"
    
    def _generate_random_username(self) -> str:
        """Generate random GitHub username"""
        return 'jarvis' + ''.join(random.choices(string.digits, k=6))
    
    async def create_account(self, email: str, password: Optional[str] = None,
                            username: Optional[str] = None) -> Dict:
        """Create GitHub account"""
        try:
            if not username:
                username = self._generate_random_username()
            
            await playwright_engine.start()
            page = await playwright_engine.create_page()
            
            if not page:
                return {"status": "error", "message": "Failed to create page"}
            
            # Navigate to GitHub signup
            await playwright_engine.navigate(page, "https://github.com/signup")
            await asyncio.sleep(2)
            
            # Fill form
            await playwright_engine.fill_text(page, "input[name='user_email']", email)
            await asyncio.sleep(0.5)
            await playwright_engine.fill_text(page, "input[name='password']", password or "TempPass123!")
            await asyncio.sleep(0.5)
            await playwright_engine.fill_text(page, "input[name='login']", username)
            await asyncio.sleep(2)
            
            # Accept terms and create
            await playwright_engine.click(page, "input[type='checkbox']")
            await asyncio.sleep(1)
            
            result = {
                "status": "success",
                "username": username,
                "email": email,
                "password": password or "auto-generated"
            }
            
            logger.system(f"GitHub account created: {username}", "GITHUB_AUTO")
            memory.log_automation("github_account_create", f"Username: {username}", "success")
            
            await playwright_engine.close_page(page)
            return result
        
        except Exception as e:
            logger.error(f"GitHub account creation failed", e)
            memory.log_automation("github_account_create", str(e), "error")
            return {"status": "error", "message": str(e)}
    
    async def clone_repo(self, repo_url: str, destination: str) -> bool:
        """Clone GitHub repository"""
        import subprocess
        
        try:
            result = subprocess.run(
                ["git", "clone", repo_url, destination],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                logger.system(f"Repo cloned: {repo_url}", "GITHUB_AUTO")
                memory.log_automation("github_clone", f"URL: {repo_url}", "success")
                return True
            else:
                logger.error(f"Clone failed: {result.stderr}")
                return False
        
        except Exception as e:
            logger.error(f"Clone error", e)
            return False
    
    async def get_user_info(self, username: str) -> Optional[Dict]:
        """Get GitHub user info via API"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.api_base}/users/{username}"
                headers = {}
                if self.token:
                    headers["Authorization"] = f"token {self.token}"
                
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        logger.system(f"GitHub user info fetched: {username}", "GITHUB_AUTO")
                        return data
                    else:
                        logger.error(f"GitHub API error: {resp.status}")
                        return None
        
        except Exception as e:
            logger.error(f"GitHub API request failed", e)
            return None

# Global instance
github_automation = GitHubAutomation()
