"""Browser tests: a real server in simulated-AI mode, driven by headless Chromium.

Skipped automatically when Playwright or its browser isn't installed.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url(tmp_path_factory):
    port = _free_port()
    env = {**os.environ, "DATABASE_PATH": str(tmp_path_factory.mktemp("e2e") / "e2e.db"),
           "AI_MODE": "mock", "OPENAI_API_KEY": "", "SEED_DEMO_DATA": "true", "DEMO_MESSAGE_LIMIT": "0"}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    else:
        server.kill()
        pytest.fail("The test server did not start.")
    yield url
    server.terminate()
    server.wait(timeout=10)


@pytest.fixture(scope="session")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Exception as exc:  # browser binaries not downloaded
            pytest.skip(f"Chromium is not installed (run `playwright install chromium`): {exc}")
        yield chromium
        chromium.close()


SKIP_DEMO_NOTICE = "localStorage.setItem('mm_demo_notice_seen', '1')"  # tests/test_ui.py checks the notice itself


@pytest.fixture
def page(browser):
    """A fresh browser profile per test, so each test is a new visitor. Fails on any page error."""
    context = browser.new_context(viewport={"width": 1400, "height": 900})
    context.add_init_script(SKIP_DEMO_NOTICE)
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    yield page
    context.close()
    assert not errors, f"JavaScript errors: {errors}"


@pytest.fixture
def phone(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    context.add_init_script(SKIP_DEMO_NOTICE)
    yield context.new_page()
    context.close()
