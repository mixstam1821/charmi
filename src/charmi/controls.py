"""Charts with a control above them, built from raw ECharts options.

The high-level functions use these too, through ``dropdown=``, ``tabs=``, ``slider=`` and so on.
"""

from __future__ import annotations

from typing import Any

from ._serialize import JS, dumps, js
from .blocks import Chart, Option


def _switch(kind: str, options_map: dict, height: Any, title: str, col_span: int, **extra: Any) -> Chart:
    if not options_map:
        raise ValueError(f"{kind}: options_map is empty")
    return Chart(options=dict(options_map), title=title, height=height, col_span=col_span,
                 control={"kind": kind, "keys": [str(k) for k in options_map], **extra})


def with_dropdown(options_map: dict[str, Option], height: Any = "420px", title: str = "", label: str = "View", col_span: int = 1) -> Chart:
    """A dropdown that switches between complete options: ``{"Label": option, ...}``."""
    return _switch("select", options_map, height, title, col_span, label=label)


def with_tabs(options_map: dict[str, Option], height: Any = "420px", title: str = "", col_span: int = 1) -> Chart:
    """Tab buttons that switch between complete options."""
    return _switch("tabs", options_map, height, title, col_span)


def with_slider(options_map: dict[str, Option], height: Any = "420px", title: str = "", label: str = "Value",
                col_span: int = 1, interval_ms: int = 1100) -> Chart:
    """A slider, with a play button, that steps through complete options in order."""
    return _switch("slider", options_map, height, title, col_span, label=label, interval=interval_ms)


def _series_toggle(ui: str, series: dict[str, dict], base: Option, **kw: Any) -> Chart:
    label = kw.pop("label", "")
    names = [str(k) for k in series]
    full = [{**s, "name": n} for n, s in zip(names, series.values())]
    # Fix each colour to its series, so hiding one does not recolour the others.
    for i, s in enumerate(full):
        item = s.get("itemStyle") or {}
        if "color" not in item:
            s["itemStyle"] = {**item, "color": f"charmi:c{i}"}
        if s.get("type") == "line" and "color" not in (s.get("lineStyle") or {}):
            s["lineStyle"] = {**(s.get("lineStyle") or {}), "color": s["itemStyle"]["color"]}
    return Chart({**base, "series": full}, control={"kind": "series", "ui": ui, "keys": names, "label": label, "base": base}, **kw)


def with_checkboxes(series_map: dict[str, dict], base_option: Option, height: Any = "420px", title: str = "", col_span: int = 1) -> Chart:
    """One checkbox per series. ``base_option`` holds the axes and everything else shared."""
    return _series_toggle("checkbox", series_map, base_option, height=height, title=title, col_span=col_span)


def with_multiselect_dropdown(options_map: dict[str, dict], height: Any = "420px", title: str = "", label: str = "Series",
                              col_span: int = 1, base_option: Option | None = None) -> Chart:
    """Removable chips, one per series; better than checkboxes for many series.

    Pass the shared axes as ``base_option``, or under ``"_base"`` in the first series.
    """
    base = base_option or next((s["_base"] for s in options_map.values() if "_base" in s), None) or {
        "tooltip": {"trigger": "axis"}, "xAxis": {"type": "category"}, "yAxis": {"type": "value"}}
    series = {k: {a: b for a, b in s.items() if a != "_base"} for k, s in options_map.items()}
    return _series_toggle("chips", series, base, height=height, title=title, label=label, col_span=col_span)


def with_multi_dropdown(dropdowns: list[dict], builder: str, series_data: Any, base_option: Option, height: Any = "420px",
                        title: str = "", col_span: int = 1) -> Chart:
    """Several dropdowns feeding one JavaScript function.

    dropdowns : ``[{"label": "Metric", "key": "metric", "options": ["sales", "costs"]}, ...]``
    builder : a JavaScript function body that returns an option. It can read ``sel`` (the current
        choice per key), ``_mdData`` (= ``series_data``) and ``_mdBase`` (= ``base_option``).

    To write the logic in Python instead, see :func:`charmi.serve`.
    """
    fn = js(f"(function(){{const _mdData={dumps(series_data)},_mdBase={dumps(base_option)};return function(sel){{{builder}\n}};}})()")
    spec = [{"key": d["key"], "label": d.get("label", d["key"]), "options": [str(o) for o in d["options"]]} for d in dropdowns]
    return Chart({}, title=title, height=height, col_span=col_span, control={"kind": "multi", "dropdowns": spec, "fn": fn})


def _function(arg: str, body: str, data: dict[str, Any] | None) -> JS:
    consts = "".join(f"const {k}={dumps(v)};" for k, v in (data or {}).items())
    return js(f"(function(){{{consts}return function({arg}){{{body}\n}};}})()")


def with_text_input(options_fn_js: str, initial_text: str = "", placeholder: str = "Type to filter", height: Any = "420px",
                    title: str = "", label: str = "Filter", col_span: int = 1, debounce_ms: int = 300,
                    data: dict[str, Any] | None = None) -> Chart:
    """A text box feeding a JavaScript function body, which reads ``text`` and returns an option.

    ``data`` entries become constants inside the function: ``data={"rows": [...]}`` gives it ``rows``.
    """
    return Chart({}, title=title, height=height, col_span=col_span,
                 control={"kind": "text", "label": label, "placeholder": placeholder, "value": initial_text,
                          "debounce": debounce_ms, "fn": _function("text", options_fn_js, data)})


def with_number_input(param_key: str, options_fn_js: str, min_val: float = 0, max_val: float = 100, step: float = 1,
                      default: float = 10, height: Any = "420px", title: str = "", label: str = "N", unit: str = "",
                      col_span: int = 1, data: dict[str, Any] | None = None) -> Chart:
    """A numeric stepper feeding a JavaScript function body, which reads ``n`` and returns an option.

    ``param_key`` is no longer needed and is ignored.
    """
    return Chart({}, title=title, height=height, col_span=col_span,
                 control={"kind": "number", "label": label, "unit": unit, "min": min_val, "max": max_val, "step": step,
                          "value": default, "fn": _function("n", options_fn_js, data)})
