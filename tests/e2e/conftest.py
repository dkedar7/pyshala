"""Browser tests against a running PyShala.

Run locally:
    pyshala new /tmp/course && pyshala /tmp/course &
    PYSHALA_E2E_URL=http://localhost:3000 pytest tests/e2e

Screenshots are written to tests/e2e/screenshots (used by the docs gallery).
"""

import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest

BASE_URL = os.getenv("PYSHALA_E2E_URL", "")
SHOTS = Path(__file__).parent / "screenshots"

if not BASE_URL:
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture(scope="session")
def base_url() -> str:
    return BASE_URL.rstrip("/")


@pytest.fixture(scope="session")
def shots() -> Path:
    SHOTS.mkdir(exist_ok=True)
    return SHOTS


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def context(browser):
    """A browser that can reach PyShala and nothing else, as in a classroom
    without internet. Any attempt to load something from elsewhere fails the test."""
    ctx = browser.new_context(viewport={"width": 1366, "height": 860}, device_scale_factor=2)
    server = urlsplit(BASE_URL).hostname
    outside: list[str] = []

    def block(route):
        outside.append(route.request.url)
        route.abort()

    ctx.route(lambda url: url.startswith("http") and urlsplit(url).hostname != server, block)
    yield ctx
    ctx.close()
    assert not outside, f"The page needs the internet: {outside}"


@pytest.fixture
def page(context):
    pg = context.new_page()
    pg.set_default_timeout(30_000)
    frames: list[str] = []
    pg.on("websocket", lambda ws: ws.on("framereceived", lambda payload: frames.append(str(payload))))
    pg.ws_frames = frames  # type: ignore[attr-defined]
    yield pg
