"""
JARVIS MK37 - Automation Module
"""

from .playwright_engine import playwright_engine, PlaywrightEngine
from .google_automation import google_automation, GoogleAutomation
from .github_automation import github_automation, GitHubAutomation

__all__ = [
    'playwright_engine', 'PlaywrightEngine',
    'google_automation', 'GoogleAutomation',
    'github_automation', 'GitHubAutomation'
]
