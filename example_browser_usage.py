import asyncio

from core.automation.browser_fix import (
    ensure_file_readable,
    normalize_path,
    open_local_file_in_playwright,
    open_local_file_in_selenium,
    safe_browser_call,
)


async def run_playwright_demo(html_path: str):
    from playwright.async_api import async_playwright

    clean_uri = normalize_path(html_path)
    ensure_file_readable(clean_uri)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        await safe_browser_call(open_local_file_in_playwright, page, clean_uri)

        title = await page.title()
        print(f"[Playwright] Successfully opened document: {title}")
        await browser.close()


def run_selenium_demo(html_path: str):
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    clean_uri = normalize_path(html_path)
    ensure_file_readable(clean_uri)

    options = Options()
    options.add_argument("--headless")
    driver = webdriver.Chrome(options=options)

    try:
        safe_browser_call(open_local_file_in_selenium, driver, clean_uri)
        print(f"[Selenium] Successfully opened document: {driver.title}")
    finally:
        driver.quit()


if __name__ == "__main__":
    test_file = "C:/Users/LOQ/AppData/Local/Temp/tmpwj6apdb6.html"

    print("🚀 Starting browser integration test...")
    asyncio.run(run_playwright_demo(test_file))
    run_selenium_demo(test_file)
