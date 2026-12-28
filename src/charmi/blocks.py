"""Everything that can be placed on a page: charts, text, tables, KPIs, rows, dashboards."""

from __future__ import annotations

import base64
import copy
import html as _html
import io
import keyword
import re
import tokenize
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from . import page as _page
from . import style
from ._data import as_frame, is_frame
from ._serialize import clean, dumps

esc = _html.escape
Option = dict[str, Any]


def merge(base: Any, patch: Any) -> Any:
    """Deep-merge ``patch`` into a copy of ``base``.

    Dicts merge key by key. A dict patched onto a list applies to every item (style all series
    at once); a list of dicts patched onto a list merges by position. Anything else replaces.
    """
    if isinstance(base, dict) and isinstance(patch, dict):
        out = dict(base)
        for k, v in patch.items():
            out[k] = merge(base[k], v) if k in base else v
        return out
    if isinstance(base, list) and base and all(isinstance(x, dict) for x in base):
        if isinstance(patch, dict):
            return [merge(x, patch) for x in base]
        if isinstance(patch, list) and patch and all(isinstance(x, dict) for x in patch):
            n = max(len(base), len(patch))
            return [
                merge(base[i], patch[i]) if i < len(base) and i < len(patch) else (base[i] if i < len(base) else patch[i])
                for i in range(n)
            ]
    return patch


class Block:
    """Base class. Any block can be shown, saved, or placed in a row or dashboard."""

    col_span: int = 1
    title: str = ""

    def _render(self, ctx: _page.Context) -> str:
        raise NotImplementedError

    def _card(self, body: str) -> str:
        head = f'<div class="ec-card-title">{esc(str(self.title))}</div>' if self.title else ""
        return f'<section class="ec-card" style="--span:{self.col_span}">{head}{body}</section>'

    # -- output --------------------------------------------------------------

    def to_html(self, *, offline: bool | None = None, embed: bool = False) -> str:
        """The complete page as a string.

        ``offline=True`` includes ECharts itself. ``embed=True`` drops the outer margin and background,
        for use in an iframe, for example ``st.iframe(fig.to_html(embed=True))`` in Streamlit.
        """
        body, script = _page.fragment([self])
        html = _page.render(body, script, offline=offline, embed=embed)
        return html.replace("<title>charmi</title>", f"<title>{esc(str(self.title))}</title>") if self.title else html

    def save(self, path: str | Path, *, offline: bool | None = None, width: int = 1200) -> str:
        """Write ``.html`` or ``.png`` (needs ``charmi[png]``) and return the path."""
        if str(path).lower().endswith(".png"):
            return _page.write_png(self.to_html(offline=True), path, width=width)
        return _page.write(self.to_html(offline=offline), path)

    def show(self) -> None:
        """Display in the notebook, or open a browser tab when run from a script."""
        if _page.in_notebook():
            from IPython.display import HTML, display

            display(HTML(self._repr_html_()))
        else:
            _page.open_in_browser(self.to_html())

    def _height_hint(self) -> int:
        return 480

    def _repr_html_(self) -> str:
        return _page.iframe(self.to_html(embed=True), self._height_hint())

    # Blocks were plain dicts before 0.2; keep block["html"] / ["script"] / ["col_span"] readable.
    def __getitem__(self, key: str) -> Any:
        if key == "col_span":
            return self.col_span
        if key in ("html", "script"):
            if not hasattr(self, "_legacy"):
                self._legacy = dict(zip(("html", "script"), _page.fragment([self])))
            return self._legacy[key]
        raise KeyError(key)


class Chart(Block):
    """An ECharts chart, optionally with a control above it.

    Attributes
    ----------
    option : the ECharts option as a plain dict. Edit it freely, or use :meth:`update`.
    options : every option when a control switches between several, keyed by label.
    """

    def __init__(
        self,
        option: Option | None = None,
        *,
        options: dict[str, Option] | None = None,
        control: dict[str, Any] | None = None,
        title: str = "",
        height: str | int = "420px",
        col_span: int = 1,
    ) -> None:
        self.options: dict[str, Option] = options if options is not None else {"": option or {}}
        if not self.options:
            raise ValueError("a control needs at least one option to show")
        self.control = control or {"kind": "plain"}
        self.title = title
        self.height = f"{height}px" if isinstance(height, (int, float)) else height
        self.col_span = col_span

    @property
    def option(self) -> Option:
        return next(iter(self.options.values()))

    @option.setter
    def option(self, value: Option) -> None:
        self.options[next(iter(self.options))] = value

    def update(self, patch: Option | None = None, **kwargs: Any) -> Chart:
        """Merge raw ECharts settings into the chart and return it.

        A dict given for ``series`` applies to every series; a list is matched by position::

            fig.update(series={"symbolSize": 4}, yAxis={"type": "log"})
        """
        if "fn" in self.control:
            raise ValueError("this chart's option is produced by your JavaScript function; change it there")
        full = {**(patch or {}), **kwargs}
        self.options = {k: merge(o, full) for k, o in self.options.items()}
        if "base" in self.control:  # series toggles keep axes and series apart
            self.control = {**self.control, "base": {k: v for k, v in self.option.items() if k != "series"}}
        return self

    def tools(self) -> Chart:
        """Add zoom, reset and save-as-image buttons."""
        feature = {"dataZoom": {"yAxisIndex": "none"}, "restore": {}, "saveAsImage": {"pixelRatio": 2, "name": self.title or "chart"}}
        if "xAxis" not in self.option:
            del feature["dataZoom"]
        return self.update(toolbox={"right": 0, "top": 0, "feature": feature}, **({"legend": {"right": 90}} if "legend" in self.option else {}))

    def copy(self) -> Chart:
        return copy.deepcopy(self)

    def _height_hint(self) -> int:
        m = re.match(r"\s*(\d+)", self.height)
        return (int(m.group(1)) if m else 420) + (100 if self.title or len(self.control) > 1 else 50)

    def _render(self, ctx: _page.Context) -> str:
        cid = ctx.next_id()
        spec: dict[str, Any] = {k: v for k, v in self.control.items()}
        if spec["kind"] == "series":
            spec["series"] = self.option["series"]
        elif "fn" not in spec:
            spec["options"] = list(self.options.values())
        if ctx.group:
            spec["group"] = ctx.group
        if any(_is_gl(o) for o in self.options.values()):
            spec["gl"] = True
        if ctx.lazy:
            spec["lazy"] = True
        ctx.scripts.append(f"Charmi.mount({dumps(cid)}, {dumps(spec)});")
        return self._card(
            f'<div id="{cid}-ctl" class="ec-ctrls"></div>'
            f'<div id="{cid}" class="ec-chart" style="height:{esc(self.height)}"></div>'
        )

    def __repr__(self) -> str:
        kinds = sorted({s.get("type", "?") for s in _as_list(self.option.get("series"))})
        return f"<charmi.Chart {'+'.join(kinds) or 'empty'}{f' {self.title!r}' if self.title else ''}>"


def _is_gl(option: Option) -> bool:
    """Whether an option needs ECharts GL."""
    return any(k in option for k in ("grid3D", "globe", "geo3D", "mapbox3D")) or any(
        str(s.get("type", "")).endswith(("3D", "GL")) or s.get("type") == "surface" for s in _as_list(option.get("series")) if isinstance(s, dict))


def _as_list(v: Any) -> list:
    return v if isinstance(v, list) else [] if v is None else [v]


class HTML(Block):
    """A card with ready-made HTML inside (or, with ``card=False``, just the HTML)."""

    def __init__(self, body: str, *, title: str = "", col_span: int = 1, script: str = "", card: bool = True) -> None:
        self.body, self.title, self.col_span, self.script, self.card = body, title, col_span, script, card

    def _render(self, ctx: _page.Context) -> str:
        if self.script:
            ctx.scripts.append(self.script)
        return self._card(self.body) if self.card else self.body


class Row(Block):
    def __init__(self, blocks: Sequence[Any], columns: int | Sequence[float] | None = None, link: bool = False) -> None:
        self.blocks = [as_block(b) for b in blocks]
        self.columns = columns
        self.link = link

    def _render(self, ctx: _page.Context) -> str:
        if isinstance(self.columns, (list, tuple)):
            grid = " ".join(f"minmax(0,{w}fr)" for w in self.columns)
        else:
            grid = f"repeat({self.columns or sum(b.col_span for b in self.blocks) or 1},minmax(0,1fr))"
        body = _grouped(self.blocks, ctx, self.link)
        return f'<div class="ec-row" style="grid-template-columns:{grid}">{body}</div>'


class Column(Block):
    def __init__(self, blocks: Sequence[Any], col_span: int = 1) -> None:
        self.blocks, self.col_span = [as_block(b) for b in blocks], col_span

    def _render(self, ctx: _page.Context) -> str:
        return f'<div class="ec-column" style="--span:{self.col_span}">{_grouped(self.blocks, ctx, False)}</div>'


class Page(Block):
    """A dashboard. Made by :func:`dashboard`."""

    def __init__(self, blocks: Sequence[Any], title: str = "", subtitle: str = "", theme: str | None = None,
                 theme_toggle: bool = False, link: bool = False, height: str | int = "480px", lazy: bool = False) -> None:
        self.blocks = [as_block(b) for b in blocks]
        self.title, self.subtitle, self.theme = title, subtitle, theme
        self.theme_toggle, self.link, self.height, self.lazy = theme_toggle, link, height, lazy

    def _render(self, ctx: _page.Context) -> str:
        ctx.lazy = ctx.lazy or self.lazy
        return _grouped(self.blocks, ctx, self.link)

    def _height_hint(self) -> int:
        m = re.match(r"\s*(\d+)", str(self.height))
        return int(m.group(1)) if m else 480

    def to_html(self, *, offline: bool | None = None, embed: bool = False) -> str:
        body, script = _page.fragment([self])
        return _page.render(body, script, title=self.title, subtitle=self.subtitle, theme=self.theme,
                            theme_toggle=self.theme_toggle, offline=offline, embed=embed)

    def __repr__(self) -> str:
        return f"<charmi.Page {self.title!r}: {len(self.blocks)} block(s)>"


def _grouped(blocks: list[Block], ctx: _page.Context, link: bool) -> str:
    outer = ctx.group
    if link:
        ctx.group = f"group-{ctx.next_id()}"
    body = "\n".join(b._render(ctx) for b in blocks)
    ctx.group = outer
    return body


def as_block(obj: Any) -> Block:
    """Accept blocks, raw ECharts options, DataFrames, Markdown strings, and pre-0.2 block dicts."""
    if isinstance(obj, Block):
        return obj
    if isinstance(obj, dict) and "html" in obj:
        return HTML(obj["html"], script=obj.get("script", ""), col_span=obj.get("col_span", 1), card=False)
    if isinstance(obj, dict) and "series" in obj:
        return Chart(obj)
    if is_frame(obj):
        return table_block(obj)
    if isinstance(obj, str):
        if m := re.fullmatch(r"\s*#{1,3}\s+([^\n]+?)\s*", obj):  # a lone heading titles the section below it
            return HTML(f'<h2 class="ec-section">{esc(m.group(1))}</h2>', card=False)
        return text_block(obj)
    raise TypeError(
        f"cannot place a {type(obj).__name__} on a page; expected a charmi chart or block, "
        "an ECharts option dict with 'series', a DataFrame, or a string"
    )


def emit(block: Block, output: str | None, as_block: bool = False) -> Any:
    """Apply ``output=``: None returns the block, anything else displays or writes it."""
    output = output if output is not None else style.CONFIG.output
    if as_block or output is None:
        return block
    if output in ("show", "jupyter"):
        block.show()
        return None
    if output == "html_string":
        return block.to_html()
    return block.save(output)


# -- builders ----------------------------------------------------------------

def chart(option: Option, height: str | int = "420px", title: str = "", col_span: int = 1) -> Chart:
    """A chart from a raw ECharts option: the low-level entry point.

    Anything in https://echarts.apache.org/en/option.html works; use :func:`charmi.js` for callbacks.
    """
    return Chart(option, title=title, height=height, col_span=col_span)


def echarts_init(option: Option, title: str = "", height: str | int = "500px", output: str | None = None) -> Any:
    """Like :func:`chart`, with an ``output`` argument."""
    return emit(Chart(option, title=title, height=height), output)


def html_block(content: str, title: str = "", col_span: int = 1) -> HTML:
    """A card with your own HTML, inserted as is. Do not pass text from untrusted sources."""
    return HTML(f'<div class="ec-html">{content}</div>', title=title, col_span=col_span)


def text_block(content: str, title: str = "", col_span: int = 1) -> HTML:
    """A card with simple Markdown: headings, bold, italic, code, links, lists and rules.

    HTML in the text is passed through, so do not pass text from untrusted sources.
    """
    return HTML(f'<div class="ec-text">{_markdown(content)}</div>', title=title, col_span=col_span)


def code_block(source: str, title: str = "", col_span: int = 1) -> HTML:
    """Python source with syntax colours and a copy button."""
    source = source.strip("\n")
    return HTML(
        '<div class="ec-code"><button type="button" class="ec-btn ec-copy" onclick="Charmi.copy(this)">Copy</button>'
        f'<pre tabindex="0"><code>{_highlight(source)}</code></pre></div>', title=title, col_span=col_span)


def _highlight(source: str) -> str:
    lines = source.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    out, pos, prev = [], 0, ""
    try:
        for t in tokenize.generate_tokens(io.StringIO(source).readline):
            name = tokenize.tok_name[t.type]
            kind = ("s" if name in ("STRING", "FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END") else "c" if name == "COMMENT" else "n" if name == "NUMBER"
                    else "k" if name == "NAME" and keyword.iskeyword(t.string) else "f" if name == "NAME" and prev == "." else "")
            prev = t.string
            a, b = starts[t.start[0] - 1] + t.start[1] if t.start[0] <= len(lines) else len(source), 0
            b = starts[t.end[0] - 1] + t.end[1] if t.end[0] <= len(lines) else len(source)
            if kind and b > a >= pos:
                out += [esc(source[pos:a]), f'<span class="tk-{kind}">{esc(source[a:b])}</span>']
                pos = b
    except (tokenize.TokenError, SyntaxError):
        pass  # show the rest without colours
    return "".join(out) + esc(source[pos:])


def _markdown(md: str) -> str:
    def inline(s: str) -> str:
        s = re.sub(r"`([^`]+)`", lambda m: f"<code>{esc(m.group(1))}</code>", s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        return re.sub(r"(?<![\w*])\*(?!\s)([^*]+?)\*(?!\w)", r"<em>\1</em>", s)

    out: list[str] = []
    open_list = ""

    def switch(to: str) -> None:
        nonlocal open_list
        if open_list != to:
            if open_list:
                out.append(f"</{open_list}>")
            if to:
                out.append(f"<{to}>")
            open_list = to

    for line in md.strip().splitlines():
        s = line.strip()
        if m := re.match(r"(#{1,3})\s+(.*)", s):
            switch("")
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
        elif m := re.match(r"[-*]\s+(.*)", s):
            switch("ul")
            out.append(f"<li>{inline(m.group(1))}</li>")
        elif m := re.match(r"\d+\.\s+(.*)", s):
            switch("ol")
            out.append(f"<li>{inline(m.group(1))}</li>")
        else:
            switch("")
            if s == "---":
                out.append("<hr>")
            elif s:
                out.append(s if s.startswith("<") else f"<p>{inline(s)}</p>")
    switch("")
    return "\n".join(out)


def image_block(src: str | Path, title: str = "", caption: str = "", col_span: int = 1) -> HTML:
    """An image from a URL, a data URI, or a local file (which is embedded)."""
    src = str(src)
    if not src.startswith(("http://", "https://", "data:")):
        p = Path(src)
        if not p.is_file():
            raise FileNotFoundError(f"image not found: {src}")
        ext = p.suffix.lower().lstrip(".")
        mime = {"jpg": "jpeg", "svg": "svg+xml"}.get(ext, ext)
        src = f"data:image/{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"
    cap = f'<p class="ec-caption">{esc(caption)}</p>' if caption else ""
    return HTML(f'<img class="ec-image" src="{esc(src)}" alt="{esc(caption or title)}">{cap}', title=title, col_span=col_span)


def kpi_row(cards: list[dict[str, Any]], col_span: int = 1) -> HTML:
    """A row of headline numbers.

    Each card is a dict with ``label`` and ``value``, and optionally:

    - ``delta``: such as ``"+12%"``; coloured by its sign
    - ``good``: ``"down"`` when a decrease is the good direction (costs, errors)
    - ``sub``: small text after the delta
    - ``trend``: a list of numbers, drawn as a sparkline
    """
    out = []
    for c in cards:
        delta = ""
        if c.get("delta") not in (None, ""):
            d = str(c["delta"])
            sign = 1 if d.startswith("+") else -1 if d.startswith(("-", "−")) else 0
            if c.get("good") == "down":
                sign = -sign
            cls = {1: "ec-kpi-delta-pos", -1: "ec-kpi-delta-neg", 0: ""}[sign]
            delta = f'<span class="{cls}">{esc(d)}</span> '
        sub = f'<div class="ec-kpi-sub">{delta}{esc(str(c.get("sub", "")))}</div>' if delta or c.get("sub") else ""
        out.append(
            f'<div class="ec-kpi-card"><div class="ec-kpi-label">{esc(str(c["label"]))}</div>'
            f'<div class="ec-kpi-value">{esc(str(c["value"]))}</div>{sub}{_sparkline(c.get("trend"))}</div>'
        )
    return HTML(f'<div class="ec-kpi-row" style="--n:{len(cards)};--span:{col_span}">{"".join(out)}</div>', col_span=col_span, card=False)


def _sparkline(values: Any) -> str:
    v = [x for x in clean(list(values)) if x is not None] if values is not None else []
    if len(v) < 2:
        return ""
    lo, span = min(v), (max(v) - min(v)) or 1
    pts = [(i * 100 / (len(v) - 1), 29 - (x - lo) / span * 26) for i, x in enumerate(v)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return (
        '<svg class="ec-kpi-trend" viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true">'
        f'<polygon points="0,32 {line} 100,32" fill="var(--accent)" opacity="0.1"/>'
        f'<polyline points="{line}" fill="none" stroke="var(--accent)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>'
    )


def _cell(v: Any) -> str:
    v = clean(v)
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:,.5g}" if abs(v) < 1e5 else f"{v:,.0f}"
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return str(v)


def table_block(df: Any, title: str = "", numeric_cols: list[str] | None = None, max_rows: int | None = None,
                col_span: int = 1, fmt: dict[str, str] | None = None) -> HTML:
    """A plain table. ``fmt`` maps columns to format strings, e.g. ``{"price": "€{:,.2f}"}``."""
    df = as_frame(df)
    if max_rows:
        df = df.head(max_rows)
    num = {i for i, c in enumerate(df.columns)
           if (c in numeric_cols if numeric_cols is not None else pd.api.types.is_numeric_dtype(df.iloc[:, i]))}
    fmt = fmt or {}

    def text(c: Any, v: Any) -> str:
        return "–" if clean(v) is None else fmt[c].format(v) if c in fmt else _cell(v)

    cls = [' class="num"' if i in num else "" for i in range(len(df.columns))]
    head = "".join(f"<th{k}>{esc(str(c))}</th>" for k, c in zip(cls, df.columns))
    rows = "".join(
        "<tr>" + "".join(f"<td{k}>{esc(text(c, v))}</td>" for k, c, v in zip(cls, df.columns, r)) + "</tr>"
        for r in df.itertuples(index=False, name=None)
    )
    return HTML(f'<div class="ec-table-wrap"><table class="ec-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>',
                title=title, col_span=col_span)


class _PowerTable(Block):
    def __init__(self, spec: dict[str, Any], title: str, col_span: int) -> None:
        self.spec, self.title, self.col_span = spec, title, col_span

    def _render(self, ctx: _page.Context) -> str:
        cid = ctx.next_id()
        ctx.scripts.append(f"Charmi.table({dumps(cid)}, {dumps(self.spec)});")
        return self._card(f'<div id="{cid}"></div>')


def power_table(df: Any, title: str = "", col_span: int = 1, page_size: int = 10,
                editable_cols: list[str] | bool | None = None, color_cols: dict[str, dict] | None = None,
                fmt: dict[str, str] | None = None) -> Block:
    """A table with sorting, search, paging and CSV download.

    Parameters
    ----------
    editable_cols : columns that can be edited with a double-click, or ``True`` for all.
        Edits live in the page (and in the downloaded CSV); they are not sent back to Python.
    color_cols : cell colouring per column, one of::

            {"profit": {"type": "gradient", "low": 0, "high": 700,
                        "low_color": "#f85149", "high_color": "#3fb950"}}
            {"margin": {"type": "threshold", "rules": [[40, "#f85149"], [50, "#e3b341"], [999, "#3fb950"]]}}

    fmt : format strings per column. Sorting still uses the underlying values.
    """
    df = as_frame(df)
    display = None
    if fmt:
        cols = [[None if c not in fmt or clean(v) is None else fmt[c].format(v) for v in df[c]] for c in df.columns]
        display = [list(r) for r in zip(*cols)]
    editable = list(df.columns) if editable_cols is True else list(editable_cols or [])
    return _PowerTable({
        "name": title or "table",
        "cols": [str(c) for c in df.columns],
        "numeric": [bool(pd.api.types.is_numeric_dtype(df.iloc[:, i]) and not pd.api.types.is_bool_dtype(df.iloc[:, i]))
                    for i in range(len(df.columns))],
        "rows": [list(r) for r in df.itertuples(index=False, name=None)],
        "display": display, "page_size": page_size,
        "editable": [str(c) for c in editable], "colors": color_cols or {},
    }, title, col_span)


# -- layout ------------------------------------------------------------------

def row(*blocks: Any, columns: int | Sequence[float] | None = None, link: bool = False) -> Row:
    """Place blocks side by side.

    ``columns`` is a number of equal columns or a list of widths such as ``[2, 1]``.
    ``link=True`` shares the tooltip and zoom between the charts in the row.
    """
    return Row(blocks, columns, link)


def column(*blocks: Any, col_span: int = 1) -> Column:
    """Stack blocks on top of each other inside a row: ``row(big, column(small, small))``."""
    return Column(blocks, col_span)


def dashboard(blocks: Any, title: str = "", output: str | None = None, height: str | int = "480px", *,
              subtitle: str = "", theme: str | None = None, theme_toggle: bool = False, link: bool = False, lazy: bool = False) -> Any:
    """Stack blocks into a page.

    Parameters
    ----------
    blocks : a list of charts, blocks, rows, DataFrames, Markdown strings or ECharts options.
    output : None returns a :class:`Page`; ``"show"`` displays it; ``"html_string"`` returns HTML;
        a path ending in ``.html`` or ``.png`` writes a file.
    theme : overrides the global theme for this page.
    theme_toggle : add a light/dark button.
    link : share tooltip and zoom between all charts on the page.
    lazy : draw each chart when it is scrolled into view; makes very long pages open quickly.
    """
    blocks = list(blocks) if isinstance(blocks, (list, tuple)) else [blocks]
    return emit(Page(blocks, title, subtitle, theme, theme_toggle, link, height, lazy), output)


def col(df: Any, column: str) -> list:
    """A DataFrame column as a list, for use in raw ECharts options."""
    return as_frame(df)[column].tolist()
