import asyncio
import sys

from core.automation.browser_fix import (
    ensure_file_readable,
    normalize_path,
    open_local_file_in_playwright,
    open_local_file_in_selenium,
    safe_browser_call,
)


def render_html_selenium(file_path: str) -> bool:
    """Render a local HTML file with Selenium Chrome in headless mode."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    clean_uri = normalize_path(file_path)
    if not ensure_file_readable(clean_uri):
        return False

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")

    driver = webdriver.Chrome(options=options)
    try:
        safe_browser_call(open_local_file_in_selenium, driver, clean_uri)
        print(f"[Selenium] Opened title: '{driver.title}'")
        return True
    except Exception as exc:
        print(f"[Selenium] Error opening file: {exc}")
        return False
    finally:
        driver.quit()


async def render_html_playwright(file_path: str) -> bool:
    """Render a local HTML file with Playwright."""
    from playwright.async_api import async_playwright

    clean_uri = normalize_path(file_path)
    if not ensure_file_readable(clean_uri):
        return False

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            await safe_browser_call(open_local_file_in_playwright, page, clean_uri)
            title = await page.title()
            print(f"[Playwright] Opened title: '{title}'")
            return True
        except Exception as exc:
            print(f"[Playwright] Error opening file: {exc}")
            return False
        finally:
            await browser.close()


if __name__ == "__main__":
    target_file = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\LOQ\AppData\Local\Temp\tmppojoxuf8.html"

    print(f"Rendering file: {target_file}\n" + "-" * 50)
    render_html_selenium(target_file)
    asyncio.run(render_html_playwright(target_file))
