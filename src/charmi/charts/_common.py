"""Plumbing shared by every high-level chart: controls, sizing, output, and small option pieces."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .._serialize import JS, js
from ..blocks import Chart, Option, emit
from ..controls import with_dropdown, with_number_input, with_slider, with_tabs, with_text_input

FMT = js("function(v){return Charmi.fmt(v)}")


def at(param: Any, i: int) -> Any:
    """Per-series setting: lists are cycled, scalars apply to all."""
    return param[i % len(param)] if isinstance(param, (list, tuple)) else param


def series_color(i: int, color: Any) -> str | None:
    """The colour given by the user, or None to let the theme choose."""
    if isinstance(color, (list, tuple)):
        return color[i % len(color)]
    return color if i == 0 else None


def fixed_color(i: int, color: Any) -> str:
    return series_color(i, color) or f"charmi:c{i}"


def value_formatter(fmt: str | JS | None) -> JS:
    """Tooltip number format that keeps the unit from an axis format such as ``'{value} °C'``."""
    if isinstance(fmt, str) and not isinstance(fmt, JS) and "{value}" in fmt:
        from .._serialize import dumps
        return js(f"function(v){{return v==null||v==='-'?'–':{dumps(fmt)}.replace('{{value}}',Charmi.fmt(v))}}")
    return FMT


def item_colors(names: list[str], palette: list[str] | None) -> dict[str, str]:
    return {n: palette[i % len(palette)] if palette else f"charmi:c{i}" for i, n in enumerate(names)}


def drop_none(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


def legend(show: bool, **kw: Any) -> dict[str, Any]:
    return {"legend": {"top": 0, "type": "scroll", "left": "center", **kw}} if show else {}


def finish(
    build: Callable[[Any], Option],
    data: Any,
    *,
    title: str,
    height: Any,
    col_span: int,
    output: str | None,
    as_block: bool,
    resolve: Callable[[Any, Any], Any] = lambda label, v: v,
    dropdown: Any = None,
    dropdown_label: str = "View",
    tabs: Any = None,
    slider: Any = None,
    slider_label: str = "View",
    text_input: str | bool | None = None,
    text_placeholder: str = "Filter",
    text_label: str = "Filter",
    number_input: str | bool | None = None,
    number_min: float = 0,
    number_max: float = 100,
    number_step: float = 1,
    number_default: float = 10,
    number_label: str = "N",
    number_unit: str = "",
    js_data: tuple[str, Any] | None = None,
    extra: dict[str, Callable[[], Chart] | None] | None = None,
) -> Any:
    """Build the chart with whichever single control was requested.

    ``resolve(label, value)`` turns one entry of a dropdown/tabs/slider into what ``build`` takes.
    """
    on = [k for k, v in {"dropdown": dropdown, "tabs": tabs, "slider": slider, "text_input": text_input,
                         "number_input": number_input, **(extra or {})}.items() if v is not None and v is not False]
    if len(on) > 1:
        raise ValueError(f"use one control per chart, got {' and '.join(on)}; for several controls together use charmi.serve()")
    kw: dict[str, Any] = {"title": title, "height": height, "col_span": col_span}
    which = on[0] if on else ""

    if which in ("dropdown", "tabs", "slider"):
        menu = {"dropdown": dropdown, "tabs": tabs, "slider": slider}[which]
        if not isinstance(menu, dict):
            menu = {str(k): k for k in menu}
        options = {str(k): build(resolve(k, v)) for k, v in menu.items()}
        if which == "dropdown":
            c = with_dropdown(options, label=dropdown_label, **kw)
        elif which == "tabs":
            c = with_tabs(options, **kw)
        else:
            c = with_slider(options, label=slider_label, **kw)
    elif which == "text_input":
        if text_input is True:
            c = Chart(build(data), control={"kind": "text", "label": text_label, "placeholder": text_placeholder}, **kw)
        else:
            c = with_text_input(str(text_input), placeholder=text_placeholder, label=text_label, data=dict([js_data]) if js_data else None, **kw)
    elif which == "number_input":
        if number_input is True:
            c = Chart(build(data), control={"kind": "number", "label": number_label, "unit": number_unit, "min": max(1, number_min),
                                            "max": number_max, "step": number_step, "value": number_default}, **kw)
        else:
            c = with_number_input("", str(number_input), min_val=number_min, max_val=number_max, step=number_step, default=number_default,
                                  label=number_label, unit=number_unit, data=dict([js_data]) if js_data else None, **kw)
    elif which:
        assert extra is not None
        c = extra[which]()  # type: ignore[misc]
    else:
        c = Chart(build(data), **kw)
    return emit(c, output, as_block)
