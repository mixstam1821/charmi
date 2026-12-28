"""Turn blocks into HTML pages, files, browser tabs and notebook cells."""

from __future__ import annotations

import html as _html
import tempfile
import webbrowser
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING

from . import style
from ._serialize import dumps

if TYPE_CHECKING:
    from .blocks import Block

ECHARTS_VERSION = "6.1.0"
ECHARTS_CDN = f"https://cdn.jsdelivr.net/npm/echarts@{ECHARTS_VERSION}/dist/echarts.min.js"
ECHARTS_GL_CDN = "https://cdn.jsdelivr.net/npm/echarts-gl@2.1.0/dist/echarts-gl.min.js"  # 3D charts only


@cache
def asset(name: str) -> str:
    return (files("charmi") / "static" / name).read_text(encoding="utf-8")


class Context:
    """Hands out element ids for one page and collects its scripts."""

    def __init__(self) -> None:
        self._n = 0
        self.scripts: list[str] = []
        self.group: str | None = None
        self.lazy = False

    def next_id(self) -> str:
        self._n += 1
        return f"ec{self._n}"


def fragment(blocks: list[Block]) -> tuple[str, str]:
    """Render blocks to ``(html, script)`` without the surrounding page."""
    ctx = Context()
    body = "\n".join(b._render(ctx) for b in blocks)
    return body, "\n".join(ctx.scripts)


def render(
    body: str,
    script: str,
    *,
    title: str = "",
    subtitle: str = "",
    theme: str | None = None,
    theme_toggle: bool = False,
    offline: bool | None = None,
    embed: bool = False,
    echarts_src: str | None = None,
    gl_src: str | None = None,
) -> str:
    """Wrap rendered blocks in a complete HTML document."""
    active = theme or style.CONFIG.theme
    if active != "auto" and active not in style.CONFIG.themes:
        raise ValueError(f"unknown theme {active!r}; choose from {['auto', *style.CONFIG.themes]}")
    names = style.page_themes(active)
    setup = {
        "gl": gl_src or ECHARTS_GL_CDN,  # fetched by the browser when a 3D chart first appears
        "theme": active,
        "themes": {n: {"tokens": style.tokens(n), "echarts": style.echarts_theme(n)} for n in names},
    }
    inline = style.CONFIG.assets == "inline" if offline is None else offline
    if inline:
        lib = f"<script>{asset('echarts.min.js')}</script>"
        if '"gl":true' in script:  # set by Chart for 3D options
            lib += f"\n<script>{asset('echarts-gl.min.js')}</script>"
    else:
        lib = f'<script src="{_html.escape(echarts_src or ECHARTS_CDN)}"></script>'

    esc = _html.escape
    head = f'<h1 class="page-title">{esc(title)}</h1>' if title else ""
    if subtitle:
        head += f'<p class="ec-page-subtitle">{esc(subtitle)}</p>'
    button = '<button type="button" class="ec-theme-btn" onclick="Charmi.toggleTheme()">Light / dark</button>' if theme_toggle else ""
    header = f'<header class="ec-header"><div>{head}</div>{button}</header>' if (head or button) else ""
    static_theme = "light" if active == "auto" else active

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{static_theme}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title) or "charmi"}</title>
<style>
{style.css_vars(names)}
{asset("charmi.css")}
{style.custom_css()}
</style>
{lib}
<script>{asset("charmi.js")}</script>
<script>Charmi.setup({dumps(setup)});</script>
</head>
<body{' class="ec-embed"' if embed else ""}>
<main class="ec-page">
{header}
<div class="ec-dashboard">
{body}
</div>
</main>
<script>
{"Charmi.autosize();" if embed else ""}
{script}
</script>
</body>
</html>"""


# -- where the page goes -----------------------------------------------------

def in_notebook() -> bool:
    """True inside a Jupyter, VS Code or Colab kernel."""
    try:
        from IPython import get_ipython  # type: ignore[import-not-found]
    except ImportError:
        return False
    shell = get_ipython()
    return shell is not None and shell.__class__.__name__ in ("ZMQInteractiveShell", "Shell")


def iframe(page: str, height: int = 480) -> str:
    """Isolate a page in an iframe, so charts in different cells cannot affect each other."""
    return (
        f'<iframe srcdoc="{_html.escape(page, quote=True)}" '
        f'style="width:100%;height:{height}px;border:0;display:block" loading="lazy"></iframe>'
    )


def open_in_browser(page: str) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".html", prefix="charmi_", delete=False, encoding="utf-8") as f:
        f.write(page)
    webbrowser.open(Path(f.name).as_uri())
    return f.name


def write(page: str, path: str | Path) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(page, encoding="utf-8")
    return str(p)


def write_png(page: str, path: str | Path, *, width: int = 1200, scale: float = 2) -> str:
    """Screenshot a page with headless Chromium."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ImportError(
            "saving a PNG needs Playwright: pip install 'charmi[png]' && playwright install chromium"
        ) from None
    from concurrent.futures import ThreadPoolExecutor

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    def shoot() -> None:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])  # 3D without a GPU
            tab = browser.new_page(viewport={"width": width, "height": 600}, device_scale_factor=scale)
            tab.set_content(page, wait_until="load")
            # Charts further down draw when they become visible, so make everything visible.
            tab.set_viewport_size({"width": width, "height": max(600, tab.evaluate("document.documentElement.scrollHeight"))})
            tab.wait_for_timeout(2000)  # let the entry animation finish
            tab.screenshot(path=str(p), full_page=True)
            browser.close()

    # A separate thread, because notebooks already run an event loop in this one.
    with ThreadPoolExecutor(1) as pool:
        pool.submit(shoot).result()
    return str(p)
