"""
JARVIS MK37 - Playwright Automation Engine with Stealth
"""

import asyncio
from pathlib import Path
from playwright.async_api import async_playwright, Browser, Page
from typing import Callable, Optional
from core.automation.browser_fix import normalize_path, ensure_file_readable, open_local_file_in_playwright
from ..config import PLAYWRIGHT_HEADLESS
from ..logger import logger

# Try to import stealth plugin if available
try:
    from playwright_stealth import stealth
except ImportError:
    # Fallback if stealth plugin not available
    async def stealth(page):
        pass

class PlaywrightEngine:
    """Playwright automation with stealth mode"""
    
    def __init__(self, headless: bool = PLAYWRIGHT_HEADLESS):
        self.headless = headless
        self.browser: Optional[Browser] = None
        self.playwright = None
    
    async def start(self):
        """Initialize Playwright"""
        try:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=self.headless)
            logger.system("Playwright engine started", "PLAYWRIGHT")
            return self
        except Exception as e:
            logger.error(f"Playwright startup failed", e)
            return None
    
    async def create_page(self) -> Optional[Page]:
        """Create new page with stealth"""
        try:
            page = await self.browser.new_page()
            # Apply stealth to avoid detection
            await stealth(page)
            return page
        except Exception as e:
            logger.error(f"Page creation failed", e)
            return None
    
    async def navigate(self, page: Page, url: str) -> bool:
        """Navigate to URL, including local HTML files via a normalized file:/// URI."""
        try:
            candidate = str(url).strip()
            if candidate.lower().startswith("file://") or candidate.lower().endswith((".html", ".htm", ".svg", ".xml")):
                normalized = normalize_path(candidate)
                if ensure_file_readable(normalized):
                    open_local_file_in_playwright(page, normalized, retries=2, backoff=0.3, wait_until='domcontentloaded')
                    logger.system(f"Navigated to local file: {normalized}", "PLAYWRIGHT")
                    return True
            await page.goto(url, wait_until='networkidle')
            logger.system(f"Navigated to: {url}", "PLAYWRIGHT")
            return True
        except Exception as e:
            logger.error(f"Navigation failed: {url}", e)
            return False
    
    async def click(self, page: Page, selector: str) -> bool:
        """Click element"""
        try:
            await page.click(selector)
            logger.system(f"Clicked: {selector}", "PLAYWRIGHT")
            return True
        except Exception as e:
            logger.error(f"Click failed", e)
            return False
    
    async def fill_text(self, page: Page, selector: str, text: str) -> bool:
        """Fill text input"""
        try:
            await page.fill(selector, text)
            logger.system(f"Filled text: {selector}", "PLAYWRIGHT")
            return True
        except Exception as e:
            logger.error(f"Fill failed", e)
            return False
    
    async def extract_text(self, page: Page, selector: str) -> Optional[str]:
        """Extract text from element"""
        try:
            text = await page.text_content(selector)
            return text
        except Exception as e:
            logger.error(f"Extract failed", e)
            return None
    
    async def screenshot(self, page: Page, path: str) -> bool:
        """Take screenshot"""
        try:
            await page.screenshot(path=path)
            logger.system(f"Screenshot saved: {path}", "PLAYWRIGHT")
            return True
        except Exception as e:
            logger.error(f"Screenshot failed", e)
            return False
    
    async def close_page(self, page: Page):
        """Close page"""
        try:
            await page.close()
        except Exception as e:
            logger.error(f"Page close failed", e)
    
    async def stop(self):
        """Shutdown Playwright"""
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            logger.system("Playwright engine stopped", "PLAYWRIGHT")
        except Exception as e:
            logger.error(f"Playwright shutdown failed", e)

# Global instance
playwright_engine = PlaywrightEngine()
