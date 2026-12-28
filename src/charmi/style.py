"""Global look: themes, palette, fonts, custom CSS, and output defaults."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from . import _colors


@dataclass
class _Config:
    theme: str = "light"
    font_ui: str = ""
    font_mono: str = ""
    scale: float = 1.0
    palette: list[str] | None = None
    css: str = ""
    card_css: str = ""
    div_css: str = ""
    assets: str = "cdn"
    output: str | None = None
    themes: dict[str, dict[str, Any]] = field(default_factory=lambda: {k: dict(v) for k, v in _colors.THEMES.items()})


CONFIG = _Config()

_UI_STACK = "Inter, system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
_MONO_STACK = "ui-monospace, 'SF Mono', 'JetBrains Mono', Menlo, Consolas, monospace"


def set_theme(theme: str) -> None:
    """Use ``"light"``, ``"dark"``, ``"auto"`` (follow the reader's system) or a registered theme."""
    if theme != "auto" and theme not in CONFIG.themes:
        raise ValueError(f"unknown theme {theme!r}; choose from {['auto', *CONFIG.themes]}")
    CONFIG.theme = theme


def register_theme(name: str, *, base: Literal["light", "dark"] = "light", **tokens: Any) -> None:
    """Add a theme by overriding tokens of a built-in one.

    Tokens: ``bg surface border accent on_accent text text_dim muted grid good warn bad``
    plus ``palette``, ``seq`` (low to high) and ``div`` (low, middle, high), each a list of hex colours.

    Example::

        ch.register_theme("nord", base="dark", bg="#2e3440", surface="#3b4252",
                          palette=["#88c0d0", "#bf616a", "#a3be8c", "#ebcb8b"])
        ch.set_theme("nord")
    """
    known = CONFIG.themes[base]
    if bad := set(tokens) - set(known):
        raise ValueError(f"unknown theme token(s) {sorted(bad)}; choose from {sorted(known)}")
    CONFIG.themes[name] = {**known, **tokens}


def set_font(font_ui: str | None = None, font_mono: str | None = None, scale: float | None = None) -> None:
    """Set the fonts (page and charts) and/or a size multiplier such as ``1.15``."""
    if font_ui is not None:
        CONFIG.font_ui = font_ui
    if font_mono is not None:
        CONFIG.font_mono = font_mono
    if scale is not None:
        CONFIG.scale = float(scale)


def set_palette(colors: list[str]) -> None:
    """Use these colours, in order, for every series in every chart."""
    if not isinstance(colors, (list, tuple)) or not colors:
        raise ValueError("palette must be a non-empty list of colour strings")
    CONFIG.palette = list(colors)


def reset_palette() -> None:
    """Go back to the theme's own palette."""
    CONFIG.palette = None


def get_palette() -> list[str]:
    """The colours currently in use, handy when writing raw ECharts options."""
    theme = CONFIG.themes["light" if CONFIG.theme == "auto" else CONFIG.theme]
    return list(CONFIG.palette or theme["palette"])


def set_css(css: str = "", card_css: str = "", div_css: str = "") -> None:
    """Add CSS to every page.

    ``css`` takes full rules, ``card_css`` takes properties for ``.ec-card``, and
    ``div_css`` takes properties for every div in the dashboard.
    """
    CONFIG.css, CONFIG.card_css, CONFIG.div_css = css, card_css, div_css


def reset_css() -> None:
    """Remove the CSS added with :func:`set_css`."""
    set_css()


def set_assets(mode: Literal["cdn", "inline"]) -> None:
    """``"cdn"`` keeps files small; ``"inline"`` embeds ECharts (~1.1 MB) so pages work offline."""
    if mode not in ("cdn", "inline"):
        raise ValueError("assets mode must be 'cdn' or 'inline'")
    CONFIG.assets = mode


def set_output(mode: str | None) -> None:
    """Default for ``output=``. ``None`` returns chart objects; ``"show"`` displays every chart at once."""
    CONFIG.output = mode


def reset() -> None:
    """Restore every setting in this module to its default."""
    CONFIG.__dict__.update(_Config().__dict__)


# -- used by the renderer ----------------------------------------------------

def _font(kind: str) -> str:
    name, stack = (CONFIG.font_ui, _UI_STACK) if kind == "ui" else (CONFIG.font_mono, _MONO_STACK)
    if not name:
        return stack
    # A single family is quoted; a full CSS stack is used as given.
    return f"{name}, {stack}" if "," in name else f"'{name}', {stack}"


def tokens(name: str) -> dict[str, Any]:
    t = dict(CONFIG.themes[name])
    if CONFIG.palette:
        t["palette"] = CONFIG.palette
    t["font"] = _font("ui")
    return t


def page_themes(active: str) -> list[str]:
    """Themes a page needs: the active one and its light/dark counterpart."""
    if active == "auto":
        return ["light", "dark"]
    return [active, "light" if CONFIG.themes[active]["scheme"] == "dark" else "dark"]


def css_vars(names: list[str]) -> str:
    px = round(16 * CONFIG.scale, 2)
    sizes = {"base": 0.9375, "sm": 0.8125, "xs": 0.75, "lg": 1.125, "xl": 1.375, "2xl": 1.75}
    root = [f"--fs-{k}: {round(px * v, 2)}px" for k, v in sizes.items()]
    root += [f"--font-ui: {_font('ui')}", f"--font-mono: {_font('mono')}", "--radius: 12px"]
    out = [":root { " + "; ".join(root) + " }"]
    for n in names:
        t = tokens(n)
        v = "; ".join(
            f"--{k.replace('_', '-')}: {t[k]}"
            for k in ("bg", "surface", "border", "accent", "on_accent", "muted", "text", "text_dim", "good", "warn", "bad")
        )
        # --accent2 is kept for custom CSS written against earlier versions.
        out.append(f':root[data-theme="{n}"] {{ {v}; --accent2: {t["good"]}; color-scheme: {t["scheme"]} }}')
    return "\n".join(out)


def custom_css() -> str:
    parts = []
    if CONFIG.card_css.strip():
        parts.append(f".ec-card {{ {CONFIG.card_css} }}")
    if CONFIG.div_css.strip():
        parts.append(f".ec-dashboard div {{ {CONFIG.div_css} }}")
    parts.append(CONFIG.css)
    return "\n".join(parts)


def echarts_theme(name: str) -> dict[str, Any]:
    """An ECharts theme built from the same tokens as the page CSS."""
    t, s = tokens(name), CONFIG.scale
    size = round(12 * s, 1)
    label = {"color": t["text_dim"], "fontSize": size}
    ring = {"borderColor": t["surface"], "borderWidth": 2}

    def axis(grid: bool, line: bool) -> dict[str, Any]:
        return {
            "axisLine": {"show": line, "lineStyle": {"color": t["border"]}},
            "axisTick": {"show": False},
            "axisLabel": label,
            "splitLine": {"show": grid, "lineStyle": {"color": t["grid"]}},
            "splitArea": {"show": False},
            "nameTextStyle": {**label, **({"align": "left"} if grid else {})},
        }

    slider = {
        "borderColor": t["border"], "fillerColor": t["grid"], "textStyle": label,
        "handleStyle": {"color": t["surface"], "borderColor": t["muted"]},
        "moveHandleStyle": {"color": t["border"]},
        "dataBackground": {"lineStyle": {"color": t["border"]}, "areaStyle": {"color": t["grid"]}},
        "selectedDataBackground": {"lineStyle": {"color": t["accent"]}, "areaStyle": {"color": t["accent"], "opacity": 0.12}},
    }
    return {
        "color": t["palette"],
        "backgroundColor": "transparent",
        "darkMode": t["scheme"] == "dark",
        "textStyle": {"fontFamily": _font("ui"), "fontSize": size, "color": t["text_dim"]},
        "title": {"textStyle": {"color": t["text"], "fontSize": round(15 * s, 1), "fontWeight": 600}, "subtextStyle": label},
        "legend": {"textStyle": label, "inactiveColor": t["border"], "pageTextStyle": label, "itemWidth": 14, "itemHeight": 10,
                   "pageIconColor": t["text_dim"], "pageIconInactiveColor": t["border"]},
        "tooltip": {
            "backgroundColor": t["surface"], "borderColor": t["border"], "borderWidth": 1, "padding": [8, 12],
            "textStyle": {"color": t["text"], "fontSize": size, "fontFamily": _font("ui")},
            "extraCssText": "border-radius:8px;box-shadow:0 6px 20px rgba(0,0,0,.14);",
            "axisPointer": {"lineStyle": {"color": t["muted"]}, "crossStyle": {"color": t["muted"]}, "shadowStyle": {"color": t["grid"], "opacity": 0.6}},
        },
        "categoryAxis": axis(False, True), "valueAxis": axis(True, False),
        "logAxis": axis(True, False), "timeAxis": axis(False, True),
        "line": {"lineStyle": {"width": 2}, "symbol": "circle", "symbolSize": 7},
        "bar": {"itemStyle": {}},
        "pie": {"itemStyle": ring, "label": label}, "funnel": {"label": label},
        "scatter": {"itemStyle": {"borderColor": t["surface"], "borderWidth": 1}},
        "graph": {"label": label, "lineStyle": {"color": t["muted"]}},
        "sankey": {"label": label}, "chord": {"label": label},
        "tree": {"label": label, "lineStyle": {"color": t["border"]}},
        "sunburst": {"itemStyle": ring},
        "treemap": {"itemStyle": {"borderColor": t["surface"]}},
        "gauge": {"title": {"color": t["text_dim"]}, "detail": {"color": t["text"]}},
        "radar": {"axisName": label, "axisLine": {"lineStyle": {"color": t["border"]}},
                  "splitLine": {"lineStyle": {"color": t["border"]}}, "splitArea": {"show": False}},
        "parallel": {"parallelAxisDefault": {}},
        "visualMap": {"textStyle": label, "handleStyle": {"borderColor": t["surface"]}},
        "dataZoom": slider,
        "toolbox": {"iconStyle": {"borderColor": t["muted"]}, "emphasis": {"iconStyle": {"borderColor": t["accent"]}}},
        "markPoint": {"label": {"color": "#fff"}},
    }
