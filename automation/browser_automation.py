"""
Lightweight Playwright helper functions for Jarvis automation.
Install: `pip install playwright` then `playwright install`.
This module exposes simple functions used by autonomous tasks.
"""
from playwright.sync_api import sync_playwright


def search_google(query: str, headless: bool = True):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://www.google.com")
        page.fill('input[name=q]', query)
        page.keyboard.press('Enter')
        page.wait_for_load_state('networkidle')
        results = page.content()
        browser.close()
        return results


if __name__ == "__main__":
    print("Testing search...")
    html = search_google("site:example.com playwright")
    print(len(html))
