import pytest

import charmi as ch


@pytest.fixture(autouse=True)
def _defaults():
    ch.reset()
    yield
    ch.reset()


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        except Exception as e:
            pytest.skip(f"Chromium is not available: {e}")
        yield b
        b.close()


@pytest.fixture
def open_page(browser):
    """Open a block (or URL) in Chromium. JavaScript errors fail the test."""
    pages, errors = [], []

    def go(target):
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        pages.append(page)
        page.on("pageerror", lambda e: errors.append(str(e)))
        if isinstance(target, str) and target.startswith("http"):
            page.goto(target)
        else:
            page.set_content(target if isinstance(target, str) else target.to_html(offline=True))
        page.wait_for_function("window.Charmi")
        return page

    yield go
    for p in pages:
        p.close()
    assert errors == []
