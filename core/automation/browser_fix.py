"""
Utility helpers to normalize local file paths for browser usage and provide safe
retry wrappers for browser calls (Playwright and Selenium). Designed to fix
common issues opening file:/// URIs on Windows and Unix and to add robust
error handling for transient browser exceptions.

Provides:
- normalize_path(path_like) -> str (returns file:// URI)
- ensure_file_readable(path_like) -> bool
- safe_browser_call(func, retries=2, backoff=0.5, exceptions=(Exception,))
- open_local_file_in_playwright(page, path, **kwargs)
- open_local_file_in_selenium(driver, path, **kwargs)
- run_self_test() -> dict  # unit-like test for basic behaviors

This module is defensive: Playwright/Selenium imports are optional and only
used when the respective helper is invoked.
"""
from __future__ import annotations

import os
import time
import logging
import tempfile
import json
import traceback
from pathlib import Path
from typing import Callable, Any
from urllib.parse import urlparse, unquote

logger = logging.getLogger("browser_fix")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[browser_fix] %(levelname)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def _uri_to_path(uri: str) -> Path:
    parsed = urlparse(uri)
    if parsed.scheme != "file":
        raise ValueError("URI is not a file URI")
    path = unquote(parsed.path)
    # On Windows the path may start with a leading slash before drive letter: '/C:/...'
    if os.name == "nt" and path.startswith("/") and len(path) > 2 and path[1].isalpha() and path[2] == ":":
        path = path.lstrip("/")
    return Path(path)


def normalize_path(path_like: str | Path) -> str:
    """Return a normalized file:// URI for use with browser.get/goto.

    Accepts either a local path or an existing file:// URI and normalizes it
    (resolves symlinks, makes absolute) before returning an as_uri() string.
    """
    if isinstance(path_like, str) and path_like.lower().startswith("file://"):
        p = _uri_to_path(path_like)
    else:
        p = Path(path_like)
    # Resolve to absolute path where possible
    try:
        p_resolved = p.resolve(strict=False)
    except Exception:
        p_resolved = p
    uri = p_resolved.as_uri()
    logger.debug(f"normalize_path: {path_like} -> {uri}")
    return uri


def ensure_file_readable(path_like: str | Path) -> bool:
    """Check that the given path exists and is readable by the current process.

    Accepts either a path or a file:// URI.
    """
    try:
        if isinstance(path_like, str) and path_like.lower().startswith("file://"):
            p = _uri_to_path(path_like)
        else:
            p = Path(path_like)
        exists = p.exists()
        readable = os.access(str(p), os.R_OK)
        logger.debug(f"ensure_file_readable: exists={exists}, readable={readable}, path={p}")
        return exists and readable
    except Exception as e:
        logger.warning(f"ensure_file_readable error: {e}")
        return False


def safe_browser_call(func: Callable[..., Any], *args: Any, retries: int = 2, backoff: float = 0.5, exceptions: tuple[type[BaseException], ...] = (Exception,), **kwargs: Any) -> Any:
    """Call func(*args, **kwargs) safely with retries and exponential backoff.

    Supports both call styles:
    - safe_browser_call(lambda: page.goto(uri))
    - safe_browser_call(open_local_file_in_playwright, page, uri)
    """
    attempt = 0
    while True:
        try:
            attempt += 1
            return func(*args, **kwargs)
        except exceptions as e:
            logger.warning(f"Browser call failed (attempt {attempt}/{retries+1}): {e}")
            if attempt > retries:
                logger.error("All retries exhausted for browser call. Raising.")
                logger.debug(traceback.format_exc())
                raise
            sleep_time = backoff * (2 ** (attempt - 1))
            logger.info(f"Retrying after {sleep_time:.2f}s...")
            time.sleep(sleep_time)


# Playwright helper
def open_local_file_in_playwright(page, path: str | Path, retries: int = 2, backoff: float = 0.5, wait_until: str | None = None) -> None:
    """Open a local file in a Playwright page safely.

    Example:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            open_local_file_in_playwright(page, 'C:/repo/index.html')
    """
    uri = normalize_path(path)
    if not ensure_file_readable(uri):
        raise FileNotFoundError(f"Local file not readable: {path}")

    def _goto():
        # Playwright's goto accepts file:// URIs
        if wait_until:
            return page.goto(uri, wait_until=wait_until)
        return page.goto(uri)

    return safe_browser_call(_goto, retries=retries, backoff=backoff, exceptions=(Exception,))


# Selenium helper
def open_local_file_in_selenium(driver, path: str | Path, retries: int = 2, backoff: float = 0.5) -> None:
    """Open a local file in a Selenium webdriver safely.

    Example:
        from selenium import webdriver
        driver = webdriver.Chrome()
        open_local_file_in_selenium(driver, '/path/to/index.html')
    """
    uri = normalize_path(path)
    if not ensure_file_readable(uri):
        raise FileNotFoundError(f"Local file not readable: {path}")

    def _get():
        return driver.get(uri)

    return safe_browser_call(_get, retries=retries, backoff=backoff, exceptions=(Exception,))


# --- Simple unit-like test function
def run_self_test() -> dict:
    """Run simple tests:
    - normalize_path for raw path and file:// URI
    - ensure_file_readable for created temp file
    - safe_browser_call retry behavior with a simulated flaky function

    Returns a dict with results.
    """
    results = {"normalize_raw": None, "normalize_uri": None, "readable": None, "retry_test": None}
    tmp_file = None
    try:
        # create temporary html file
        fd, tmp_path = tempfile.mkstemp(suffix=".html")
        os.close(fd)
        tmp_file = Path(tmp_path)
        tmp_file.write_text("<html><body>hello</body></html>", encoding="utf-8")

        # test normalize_path with raw path
        raw_norm = normalize_path(tmp_file)
        results["normalize_raw"] = raw_norm

        # test normalize_path with file:// URI input
        file_uri = raw_norm
        uri_norm = normalize_path(file_uri)
        results["normalize_uri"] = uri_norm

        # ensure readability
        readable = ensure_file_readable(file_uri)
        results["readable"] = bool(readable)

        # test safe_browser_call with a flaky function and arguments
        state = {"calls": 0}

        def flaky(value: str):
            state["calls"] += 1
            if state["calls"] < 3:
                raise RuntimeError("transient error simulated")
            return value

        val = safe_browser_call(flaky, "ok", retries=3, backoff=0.01, exceptions=(RuntimeError,))
        results["retry_test"] = {"value": val, "calls": state["calls"]}

        return results
    except Exception as e:
        logger.error(f"run_self_test failed: {e}")
        logger.debug(traceback.format_exc())
        results["error"] = str(e)
        return results
    finally:
        try:
            if tmp_file and tmp_file.exists():
                tmp_file.unlink()
        except Exception:
            pass


if __name__ == "__main__":
    import json

    print(json.dumps(run_self_test(), ensure_ascii=False, indent=2))
