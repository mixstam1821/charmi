"""Charts on x/y axes: line, bar, scatter, candlestick."""

from __future__ import annotations

from typing import Any

import numpy as np

from .._data import as_frame, axis_type, column, is_frame, labels, pick, values, xy
from .._serialize import clean, js
from ..controls import _series_toggle
from ._common import FMT, at, drop_none, finish, fixed_color, legend, series_color, value_formatter

_PLAIN = js("function(v){return String(v)}")  # years should read 2020, not 2,020
SAMPLE_ABOVE = 2000


def _marks(avg: bool, hi: bool, lo: bool, target: float | None, target_label: str, axis: str = "yAxis") -> dict[str, Any]:
    """markLine / markPoint for averages, extremes and a target."""
    lines: list[dict[str, Any]] = []
    muted = {"color": "charmi:muted", "type": "dashed", "width": 1.5}
    if avg:
        lines.append({"type": "average", "name": "Average", "lineStyle": muted,
                      "label": {"formatter": js("function(p){return 'Avg '+Charmi.fmt(p.value)}"), "position": "insideEndTop", "color": "charmi:text_dim"}})
    if target is not None:
        lines.append({axis: target, "name": target_label, "lineStyle": {"color": "charmi:bad", "type": "dashed", "width": 1.5},
                      "label": {"formatter": f"{target_label} {{c}}", "position": "insideEndTop", "color": "charmi:text"}})
    out: dict[str, Any] = {}
    if lines:
        out["markLine"] = {"symbol": "none", "data": lines}
    pts = [{"type": t, "name": n} for on, t, n in ((hi, "max", "Max"), (lo, "min", "Min")) if on]
    if pts:
        out["markPoint"] = {"data": pts, "symbolSize": 44, "label": {"fontSize": 10, "formatter": js("function(p){return Charmi.fmt(p.value)}")}}
    return out


def _zoom(on: bool, start: float, end: float, axis: str = "xAxisIndex") -> dict[str, Any]:
    if not on:
        return {}
    return {"dataZoom": [{"type": "slider", axis: 0, "start": start, "end": end, "bottom": 6, "height": 22},
                         {"type": "inside", axis: 0, "start": start, "end": end}]}


def _grid(has_top: bool, zoom: bool) -> dict[str, Any]:
    return {"left": 8, "right": 24, "top": 44 if has_top else 18, "bottom": 48 if zoom else 8, "outerBoundsMode": "same", "outerBoundsContain": "all"}


def _menu(df: Any, series: dict[str, list]):
    """Entries of dropdown= / tabs= / slider=: a column, values, or several named series."""
    def one(v: Any) -> list:
        if isinstance(v, str) and df is None:
            if v in series:
                return series[v]
            raise KeyError(f"no series {v!r}; available: {', '.join(series)}")
        return pick(df, v)

    def resolve(label: Any, v: Any) -> dict[str, list]:
        if isinstance(v, dict):
            return {str(k): one(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)) and v and all(isinstance(c, str) for c in v):
            return {c: one(c) for c in v}
        return {str(label): one(v)}
    return resolve


def _toggles(build: Any, series: dict[str, list], checkboxes: bool, multiselect: bool, label: str, kw: dict) -> dict[str, Any]:
    def make(ui: str):
        def go():
            opt = build(series)
            base = {k: v for k, v in opt.items() if k not in ("series", "legend")}  # the control doubles as the legend
            left = base["yAxis"][0] if isinstance(base["yAxis"], list) else base["yAxis"]
            base["grid"] = {**base["grid"], "top": 44 if left.get("name") else 18}
            return _series_toggle(ui, {s["name"]: s for s in opt["series"]}, base, label=label if ui == "chips" else "", **kw)
        return go
    return {"checkboxes": make("checkbox") if checkboxes else None, "multiselect": make("chips") if multiselect else None}


def line(
    data: Any = None, x: Any = None, y: Any = None, *,
    by: str | None = None,
    # one control
    dropdown: Any = None, dropdown_label: str = "Metric",
    tabs: Any = None,
    checkboxes: bool = False,
    multiselect: bool = False, multiselect_label: str = "Series",
    slider: Any = None, slider_label: str = "View",
    text_input: str | bool | None = None, text_placeholder: str = "Filter", text_label: str = "Filter",
    number_input: str | bool | None = None, number_min: float = 0, number_max: float = 100, number_step: float = 1,
    number_default: float = 10, number_label: str = "N", number_unit: str = "",
    # style; lists apply per series
    smooth: bool | list[bool] = True, area: bool | list[bool] = False, area_opacity: float | list[float] = 0.15,
    gradient_area: bool = False, step: str | None = None, color: str | list[str] | None = None,
    line_width: float | list[float] = 2, line_style: str | list[str] = "solid",
    symbol: str | list[str] = "circle", symbol_size: float | list[float] = 7, show_symbols: bool | None = None,
    stacked: bool = False, connect_nulls: bool = False,
    # second y axis
    y2: Any = None, y2_name: str = "", y2_color: str | None = None, y2_formatter: Any = None,
    # marks
    mark_avg: bool | list[bool] = False, mark_max: bool | list[bool] = False, mark_min: bool | list[bool] = False,
    mark_target: float | None = None, mark_target_label: str = "Target",
    # zoom and axes
    zoom: bool = False, zoom_start: float = 0, zoom_end: float = 100,
    x_name: str = "", y_name: str = "", y_min: float | None = None, y_max: float | None = None,
    y_formatter: Any = None, x_rotate: float = 0, x_type: str | None = None,
    # chart
    title: str = "", legend: bool = True, tooltip_fmt: Any = None, height: Any = "420px", col_span: int = 1,
    output: str | None = None, _as_block: bool = False,
) -> Any:
    """Line and area charts.

    ::

        line(df)                                 # every numeric column against the index
        line(df, "date", "sales")                # one column
        line(df, "date", ["sales", "costs"])     # several
        line(df, "date", {"Revenue": "sales"})   # renamed
        line(df, "date", "temp", by="station")   # long format, one line per station
        line(months, sales)                      # lists, arrays, Series
        line(months, {"Sales": sales, "Costs": costs})

    Dates get a time axis and numbers a numeric axis, so uneven spacing is drawn to scale.
    Missing values leave gaps unless ``connect_nulls=True``. Long series are downsampled on
    screen (LTTB), which keeps their shape.

    Controls (one per chart)
    ------------------------
    dropdown, tabs, slider : a list of columns, or ``{"Label": column | values | {"Name": column}}``
    checkboxes, multiselect : ``True`` to show or hide series
    text_input : ``True`` filters categories by name; or a JavaScript body using ``text`` and ``_lineData``
    number_input : ``True`` keeps the N largest; or a JavaScript body using ``n`` and ``_lineData``

    Other parameters
    ----------------
    show_symbols : ``None`` draws points only when there are few of them.
    step : ``"start"``, ``"middle"`` or ``"end"``.
    y_formatter : such as ``"{value} °C"``; also used in the tooltip.
    x_type : force ``"category"``, ``"time"``, ``"value"`` or ``"log"``.
    """
    df, x_vals, series = xy("line", data, x, y, by)
    kind = x_type or ("category" if text_input is True or number_input is True else axis_type(x_vals))
    n = len(x_vals)
    second = pick(df, y2) if y2 is not None else None

    def points(vals: list) -> list:
        return vals if kind == "category" else [[a, b] for a, b in zip(x_vals, vals)]

    def build(sd: dict[str, list]) -> dict[str, Any]:
        symbols = n <= 30 if show_symbols is None else show_symbols
        out = []
        for i, (name, vals) in enumerate(sd.items()):
            c = series_color(i, color)
            s: dict[str, Any] = {
                "name": name or y_name or title or "Value", "type": "line", "data": points(vals),
                "smooth": bool(at(smooth, i)) and not step,
                "step": step, "showSymbol": symbols, "symbol": at(symbol, i), "symbolSize": at(symbol_size, i),
                "lineStyle": drop_none({"width": at(line_width, i), "type": at(line_style, i), "color": c}),
                "itemStyle": {"color": c} if c else None,
                "stack": "total" if stacked else None, "connectNulls": connect_nulls or None,
                "sampling": "lttb" if n > SAMPLE_ABOVE else None,
                **_marks(at(mark_avg, i), at(mark_max, i), at(mark_min, i), mark_target if i == 0 else None, mark_target_label),
            }
            if at(area, i) or gradient_area:
                if gradient_area:
                    base = c if c else f"charmi:c{i}"
                    # A user colour may be in any CSS format, so fade it with opacity rather than alpha.
                    stops = [{"offset": 0, "color": base if c else f"{base}/0.35"}, {"offset": 1, "color": "rgba(128,128,128,0)" if c else f"{base}/0.01"}]
                    s["areaStyle"] = {"opacity": 0.4 if c else 1,
                                      "color": {"type": "linear", "x": 0, "y": 0, "x2": 0, "y2": 1, "colorStops": stops}}
                else:
                    s["areaStyle"] = {"opacity": 0.6 if stacked and area_opacity == 0.15 else at(area_opacity, i)}
            out.append(drop_none(s))
        y_axis: Any = drop_none({"type": "value", "name": y_name, "min": y_min, "max": y_max,
                                 "scale": True if not (stacked or at(area, 0) or gradient_area) else None,
                                 "axisLabel": {"formatter": y_formatter} if y_formatter else None})
        if second is not None:
            c2 = y2_color or f"charmi:c{len(sd)}"
            y_axis = [y_axis, drop_none({"type": "value", "name": y2_name, "position": "right", "scale": True, "splitLine": {"show": False},
                                         "axisLabel": {"formatter": y2_formatter} if y2_formatter else None})]
            out.append({"name": y2_name or "Right axis", "type": "line", "data": points(second), "yAxisIndex": 1, "smooth": True,
                        "showSymbol": symbols, "lineStyle": {"color": c2}, "itemStyle": {"color": c2},
                        "tooltip": {"valueFormatter": value_formatter(y2_formatter)}})
        x_axis: dict[str, Any] = {"type": kind, "name": x_name or None, "nameLocation": "middle", "nameGap": 30,
                                  "axisLabel": {"rotate": x_rotate, "hideOverlap": True}}
        if kind == "category":
            x_axis.update(data=labels(x_vals), boundaryGap=False if n > 1 else True)
        elif kind == "value":
            x_axis.update(min="dataMin", max="dataMax", axisPointer={"label": {"formatter": js("function(p){return String(p.value)}")}})
            x_axis["axisLabel"]["formatter"] = _PLAIN
        show_legend = legend and len(out) > 1
        return {
            "tooltip": drop_none({"trigger": "axis", "formatter": tooltip_fmt, "valueFormatter": value_formatter(y_formatter)}),
            "grid": _grid(show_legend or bool(y_name or y2_name), zoom),
            "xAxis": drop_none(x_axis), "yAxis": y_axis, "series": out,
            **_legend(show_legend), **_zoom(zoom, zoom_start, zoom_end),
        }

    kw = {"title": title, "height": height, "col_span": col_span}
    return finish(
        build, series, resolve=_menu(df, series), output=output, as_block=_as_block, **kw,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
        text_input=text_input, text_placeholder=text_placeholder, text_label=text_label,
        number_input=number_input, number_min=number_min, number_max=number_max, number_step=number_step,
        number_default=number_default, number_label=number_label, number_unit=number_unit,
        js_data=("_lineData", {"x": x_vals, "series": series}),
        extra=_toggles(build, series, checkboxes, multiselect, multiselect_label, kw),
    )


_legend = legend  # the chart functions have a parameter of the same name


def bar(
    data: Any = None, x: Any = None, y: Any = None, *,
    by: str | None = None,
    # one control
    dropdown: Any = None, dropdown_label: str = "Metric",
    tabs: Any = None,
    checkboxes: bool = False,
    multiselect: bool = False, multiselect_label: str = "Series",
    slider: Any = None, slider_label: str = "View",
    text_input: str | bool | None = None, text_placeholder: str = "Filter", text_label: str = "Filter",
    number_input: str | bool | None = None, number_min: float = 0, number_max: float = 100, number_step: float = 1,
    number_default: float = 10, number_label: str = "N", number_unit: str = "",
    # style
    horizontal: bool = False, stacked: bool = False, waterfall: bool = False, totals: list[str] | None = None, diverging: bool = False,
    color: str | list[str] | None = None, negative_color: str | None = None,
    bar_width: Any = None, bar_max_width: float = 48, border_radius: int | list[int] = 4,
    background: bool = False, background_val: float | None = None,
    show_labels: bool = False, label_pos: str | None = None, label_fmt: Any = None,
    # marks
    mark_avg: bool | list[bool] = False, mark_max: bool | list[bool] = False, mark_min: bool | list[bool] = False,
    mark_target: float | None = None, mark_target_label: str = "Target",
    # second y axis, drawn as a line
    y2: Any = None, y2_name: str = "", y2_color: str | None = None, y2_formatter: Any = None,
    # zoom and axes
    zoom: bool = False, zoom_start: float = 0, zoom_end: float = 100,
    x_name: str = "", y_name: str = "", y_min: float | None = None, y_max: float | None = None,
    y_formatter: Any = None, x_rotate: float = 0,
    # chart
    title: str = "", legend: bool = True, height: Any = "420px", col_span: int = 1,
    output: str | None = None, _as_block: bool = False,
) -> Any:
    """Bar charts: vertical, horizontal, grouped, stacked, or above/below zero.

    Takes the same data shapes and controls as :func:`line`. JavaScript bodies read ``_barData``.

    ::

        bar(df, "product", "revenue", horizontal=True, show_labels=True)
        bar(df, "month", ["online", "retail"], stacked=True)
        bar(df, "year", "anomaly", color="#d1495b", negative_color="#2e86ab")
        bar(df, "product", "revenue", number_input=True, number_label="Top", number_default=5)

        bar(steps, changes, waterfall=True, totals=["Q2", "Net"])
        bar(ages, {"Women": w, "Men": m}, diverging=True)  # mirrored around zero

    ``waterfall`` floats each change on the running total. Bars named in ``totals`` show the total so
    far; without ``totals``, a last value equal to the sum of the others is taken as one.
    ``x_name`` always describes the categories and ``y_name`` the values, also when horizontal.
    """
    df, x_vals, series = xy("bar", data, x, y, by)
    cats = labels(x_vals)
    second = pick(df, y2) if y2 is not None else None
    if waterfall or diverging:
        if checkboxes or multiselect or text_input or number_input or second is not None:
            raise ValueError("bar(): waterfall and diverging work with dropdown, tabs and slider only")
        shared = {"color": color, "negative_color": negative_color, "show_labels": show_labels, "label_fmt": label_fmt, "x_name": x_name,
                  "y_name": y_name, "y_formatter": y_formatter, "x_rotate": x_rotate}
        return finish(
            (lambda sd: _waterfall(cats, next(iter(sd.values())), totals, **shared)) if waterfall
            else (lambda sd: _diverging(cats, sd, r=border_radius if isinstance(border_radius, int) else border_radius[0], legend_on=legend, **shared)),
            series, resolve=_menu(df, series), title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
            dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)
    if second is not None and horizontal:
        raise ValueError("bar(): y2 needs vertical bars")
    r = border_radius if isinstance(border_radius, int) else border_radius[0]
    up, down = ([0, r, r, 0], [r, 0, 0, r]) if horizontal else ([r, r, 0, 0], [0, 0, r, r])

    def cells(vals: list) -> list:
        """Round the far end of negative bars, and recolour them if asked."""
        vals = clean(vals)
        if stacked or not any(isinstance(v, (int, float)) and v < 0 for v in vals):
            return vals
        style = drop_none({"borderRadius": down, "color": negative_color})
        return [{"value": v, "itemStyle": style} if isinstance(v, (int, float)) and v < 0 else v for v in vals]

    def build(sd: dict[str, list]) -> dict[str, Any]:
        out: list[dict[str, Any]] = []
        if background:
            top = background_val or max((v for vals in sd.values() for v in clean(vals) if v is not None), default=0)
            out.append({"name": "", "type": "bar", "data": [top] * len(cats), "barGap": "-100%", "silent": True, "animation": False, "z": 1,
                        "barMaxWidth": bar_max_width, "itemStyle": {"color": "charmi:grid", "borderRadius": up}, "tooltip": {"show": False}})
        last = len(sd) - 1
        for i, (name, vals) in enumerate(sd.items()):
            c = series_color(i, color) or (f"charmi:c{i}" if background else None)
            out.append(drop_none({
                "name": name or y_name or title or "Value", "type": "bar", "data": cells(vals), "z": 2 if background else None,
                "barMaxWidth": bar_max_width, "barWidth": bar_width, "barGap": "8%" if len(sd) > 1 and not background else ("-100%" if background else None),
                "stack": "total" if stacked else None,
                "itemStyle": drop_none({"color": c, "borderRadius": up if not stacked or i == last else None,
                                        "borderColor": "charmi:surface" if stacked else None, "borderWidth": 1 if stacked else None}),
                "label": {"show": True, "position": label_pos or ("inside" if stacked else "right" if horizontal else "top"),
                          "formatter": label_fmt or js("function(p){return Charmi.fmt(p.value)}"), "fontSize": 11,
                          **({} if stacked else {"color": "charmi:text_dim"})} if show_labels else None,
                **_marks(at(mark_avg, i), at(mark_max, i), at(mark_min, i), mark_target if i == 0 else None, mark_target_label,
                         "xAxis" if horizontal else "yAxis"),
            }))
        cat = drop_none({"type": "category", "data": cats, "name": x_name or None, "inverse": True if horizontal else None,
                         "nameLocation": None if horizontal else "middle", "nameGap": None if horizontal else 30,
                         "axisLabel": {"rotate": x_rotate, "hideOverlap": True}})
        val: Any = drop_none({"type": "value", "name": y_name or None, "min": y_min, "max": y_max,
                              "nameLocation": "middle" if horizontal else None, "nameGap": 30 if horizontal else None,
                              "axisLabel": {"formatter": y_formatter} if y_formatter else None})
        if second is not None:
            c2 = y2_color or f"charmi:c{len(sd)}"
            val = [val, drop_none({"type": "value", "name": y2_name, "position": "right", "splitLine": {"show": False},
                                   "axisLabel": {"formatter": y2_formatter} if y2_formatter else None})]
            out.append({"name": y2_name or "Right axis", "type": "line", "data": second, "yAxisIndex": 1, "smooth": True, "z": 3,
                        "lineStyle": {"color": c2}, "itemStyle": {"color": c2},
                        "tooltip": {"valueFormatter": value_formatter(y2_formatter)}})
        show_legend = legend and len(sd) + (second is not None) > 1
        return {
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": value_formatter(y_formatter)},
            "grid": _grid(show_legend or bool(y_name and not horizontal) or bool(y2_name) or bool(x_name and horizontal), zoom),
            "xAxis": val if horizontal else cat, "yAxis": cat if horizontal else val, "series": out,
            **_legend(show_legend, **({"data": [s["name"] for s in out if s["name"]]} if background else {})),
            **_zoom(zoom, zoom_start, zoom_end, "yAxisIndex" if horizontal else "xAxisIndex"),
        }

    kw = {"title": title, "height": height, "col_span": col_span}
    return finish(
        build, series, resolve=_menu(df, series), output=output, as_block=_as_block, **kw,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
        text_input=text_input, text_placeholder=text_placeholder, text_label=text_label,
        number_input=number_input, number_min=number_min, number_max=min(number_max, len(cats)) if number_input is True else number_max,
        number_step=number_step, number_default=number_default, number_label=number_label, number_unit=number_unit,
        js_data=("_barData", {"x": x_vals, "series": series}),
        extra=_toggles(build, series, checkboxes, multiselect, multiselect_label, kw),
    )


def _waterfall(cats: list[str], vals: list, totals: list[str] | None, *, color: Any, negative_color: str | None, show_labels: bool, label_fmt: Any,
               x_name: str, y_name: str, y_formatter: Any, x_rotate: float) -> dict[str, Any]:
    v = [0.0 if q is None else q for q in clean(vals)]
    if totals is None:
        total = {len(v) - 1} if len(v) > 2 and np.isclose(v[-1], sum(v[:-1])) else set()
    else:
        if missing := set(totals) - set(cats):
            raise ValueError(f"bar(): totals {sorted(missing)} are not among the categories")
        total = {i for i, c in enumerate(cats) if c in totals}
    up, down = series_color(0, color) or "charmi:good", negative_color or "charmi:bad"
    data, run = [], 0.0
    for i, q in enumerate(v):
        a, b = (0.0, run if i else q) if i in total else (run, run + q)  # a total in first place is the starting value
        run = b
        # x, start, end, shown value, is it a total
        data.append({"value": [i, a, b, b if i in total else q, int(i in total)], "itemStyle": {"color": "charmi:c0" if i in total else up if q >= 0 else down}})
    # Drawn as rectangles, because stacking on an invisible bar breaks when the total crosses zero.
    draw = js(
        "function(p,api){var a=api.coord([api.value(0),api.value(1)]),b=api.coord([api.value(0),api.value(2)]),w=Math.min(56,api.size([1,0])[0]*0.62),"
        "L=[{type:'rect',shape:{x:a[0]-w/2,y:Math.min(a[1],b[1]),width:w,height:Math.max(1,Math.abs(a[1]-b[1])),r:3},style:{fill:api.visual('color')}}];"
        "if(p.dataIndex<" + str(len(v) - 1) + "){var n=api.coord([api.value(0)+1,api.value(2)]);"
        "L.push({type:'line',silent:true,shape:{x1:b[0]+w/2,y1:b[1],x2:n[0]-w/2,y2:n[1]},style:{stroke:'#8b949e',lineWidth:1,lineDash:[3,3]}})}"
        "return{type:'group',children:L}}")
    text = "(p.value[4]?'':p.value[3]>0?'+':'')+F(p.value[3])"
    return {
        "tooltip": {"trigger": "item", "formatter": js(
            f"(function(F){{return function(p){{return '<b>'+Charmi.esc(p.name)+'</b><br>'+{text}+'<br>Total: '+F(p.value[2])}}}})({value_formatter(y_formatter)})")},
        "grid": _grid(bool(y_name), False),
        "xAxis": drop_none({"type": "category", "data": cats, "name": x_name or None, "nameLocation": "middle", "nameGap": 30, "axisLabel": {"rotate": x_rotate}}),
        "yAxis": drop_none({"type": "value", "name": y_name or None, "axisLabel": {"formatter": y_formatter} if y_formatter else None}),
        "series": [
            {"name": "Change", "type": "custom", "renderItem": draw, "encode": {"x": 0, "y": [1, 2]}, "data": data},
            # Custom series cannot place labels above their shape, so invisible points carry them.
            *([{"type": "scatter", "silent": True, "symbolSize": 0.1, "data": [[d["value"][0], max(d["value"][1:3]), 0, *d["value"][3:]] for d in data],
                "label": {"show": True, "position": "top", "color": "charmi:text_dim", "fontSize": 11,
                          "formatter": label_fmt or js(f"(function(F){{return function(p){{return {text}}}}})(function(v){{return Charmi.fmt(v)}})")}}] if show_labels else []),
        ],
    }


def _diverging(cats: list[str], sd: dict[str, list], *, r: int, legend_on: bool, color: Any, negative_color: str | None, show_labels: bool,
               label_fmt: Any, x_name: str, y_name: str, y_formatter: Any, x_rotate: float) -> dict[str, Any]:
    if len(sd) != 2:
        raise ValueError(f"bar(): diverging=True compares exactly two series, got {len(sd)}")
    size = js("(function(F){return function(v){return typeof v==='number'?F(Math.abs(v)):v}})(" + value_formatter(y_formatter) + ")")
    out = []
    for i, (name, vals) in enumerate(sd.items()):
        c = negative_color if i == 1 and negative_color else series_color(i, color)
        # The first series goes right and the second left, as in earlier versions.
        out.append({"name": name, "type": "bar", "stack": "d", "barMaxWidth": 28, "data": [None if q is None else -abs(q) if i else abs(q) for q in clean(vals)],
                    "itemStyle": drop_none({"color": c, "borderRadius": [r, 0, 0, r] if i else [0, r, r, 0]}),
                    "label": {"show": show_labels, "position": "inside", "color": "#fff",
                              "formatter": label_fmt or js("function(p){return Charmi.fmt(Math.abs(p.value))}")}})
    return {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": size}, **legend(legend_on), "grid": _grid(legend_on, False),
        "xAxis": drop_none({"type": "value", "name": y_name or None, "nameLocation": "middle", "nameGap": 30, "axisLabel": {"formatter": size}}),
        "yAxis": drop_none({"type": "category", "data": cats, "name": x_name or None, "inverse": True, "axisTick": {"show": False}}),
        "series": out,
    }


def scatter(
    data: Any = None, x: Any = None, y: Any = None, *,
    by: str | None = None, size: Any = None, label: Any = None,
    series: dict[str, tuple[Any, Any]] | None = None,
    # one control
    dropdown: dict | None = None, dropdown_label: str = "View",
    tabs: dict | None = None,
    slider: dict | None = None, slider_label: str = "View",
    text_input: str | None = None, text_placeholder: str = "Filter", text_label: str = "Filter",
    number_input: str | None = None, number_min: float = 0, number_max: float = 100, number_step: float = 1,
    number_default: float = 10, number_label: str = "N", number_unit: str = "",
    # style
    color: str | list[str] | None = None, symbol_size: float | None = None, opacity: float = 0.75,
    size_values: Any = None, size_range: tuple[float, float] = (8, 40),
    regression: bool = False, regression_color: str = "charmi:muted",
    # axes
    x_name: str = "", y_name: str = "", x_min: float | None = None, x_max: float | None = None,
    y_min: float | None = None, y_max: float | None = None, x_type: str | None = None, y_type: str = "value",
    # chart
    title: str = "", legend: bool = True, tooltip_fmt: Any = None, height: Any = "460px", col_span: int = 1,
    output: str | None = None, _as_block: bool = False,
) -> Any:
    """Scatter and bubble charts.

    ::

        scatter(df, "gdp", "life_exp", by="region", size="population", label="country")
        scatter(xs, ys, regression=True)
        scatter(series={"A": (xa, ya), "B": (xb, yb)})
        scatter(tabs={"2023": (x23, y23), "2024": (x24, y24)})

    ``regression=True`` adds a least-squares line per series and shows its slope and R² on hover.
    Points with a missing coordinate are left out. JavaScript bodies read ``_scatterData``,
    ``{series name: [[x, y, size, label], ...]}``.
    """
    size = size if size is not None else size_values
    if is_frame(data) if data is not None else False:
        df = as_frame(data)
        if x is None or y is None:
            raise ValueError("scatter(): with a DataFrame, name the x and y columns")
        x_name, y_name = x_name or (x if isinstance(x, str) else ""), y_name or (y if isinstance(y, str) else "")
        cols = (pick(df, x), pick(df, y), pick(df, size) if size is not None else None, pick(df, label) if label is not None else None)
        groups = values(column(df, by)) if by else None
    else:
        if by is not None:
            raise ValueError("scatter(): by= needs a DataFrame")
        if data is not None:
            x, y = data, x if y is None else y
        cols = None if x is None else (values(x), values(y), values(size) if size is not None else None, values(label) if label is not None else None)
        groups = None

    def pack(xs: Any, ys: Any, sizes: Any = None, names: Any = None) -> list[list]:
        xs, ys = values(xs), values(ys)
        if len(xs) != len(ys):
            raise ValueError(f"scatter(): x has {len(xs)} values but y has {len(ys)}")
        rows = clean([[a, b, sizes[i] if sizes else None, names[i] if names else None] for i, (a, b) in enumerate(zip(xs, ys))])
        return [r[: 4 if names else 3 if sizes else 2] for r in rows if r[0] is not None and r[1] is not None]

    base: dict[str, list] = {}
    if series is not None:
        base = {str(k): pack(*v) for k, v in series.items()}
    elif cols is not None and groups is not None:
        order = list(dict.fromkeys(groups))
        for g in order:
            idx = [i for i, v in enumerate(groups) if v == g]
            if idx:
                base[str(clean(g))] = pack(*[[c[i] for i in idx] if c is not None else None for c in cols])
    elif cols is not None:
        base = {"": pack(*cols)}
    elif dropdown is None and tabs is None and slider is None:
        raise ValueError("scatter(): pass a DataFrame, x and y values, or series=")
    kind = x_type or (axis_type(cols[0]) if cols else "value")

    def resolve(_: Any, v: Any) -> dict[str, list]:
        return {str(k): pack(*p) for k, p in v.items()} if isinstance(v, dict) else {"": pack(*v)}

    def build(sd: dict[str, list]) -> dict[str, Any]:
        n = sum(len(p) for p in sd.values())
        sizes = [p[2] for pts in sd.values() for p in pts if len(p) > 2 and p[2] is not None] if size is not None else []
        if sizes:
            lo, hi, mn, rng = *size_range, min(sizes), (max(sizes) - min(sizes)) or 1
            # Area, not diameter, is what the eye compares, so scale by the square root.
            sym: Any = js(f"function(d){{return d[2]==null?{lo}:{lo}+{hi - lo}*Math.sqrt(Math.max(0,(d[2]-({mn}))/{rng}))}}")
        else:
            sym = symbol_size or (12 if n < 200 else 8 if n < 1500 else 4)
        out = []
        for i, (name, pts) in enumerate(sd.items()):
            c = series_color(i, color)
            out.append(drop_none({"name": name or title or "Data", "type": "scatter", "data": pts, "symbolSize": sym,
                                  "itemStyle": drop_none({"opacity": opacity, "color": c}), "emphasis": {"focus": "series" if len(sd) > 1 else "none"},
                                  "large": True if len(pts) > 5000 and not sizes else None}))
        if regression:
            for i, (name, pts) in enumerate(sd.items()):
                fit = _ols(pts) if kind != "time" else None
                if fit:
                    ends, slope, r2 = fit
                    out.append({"name": f"{name} fit".strip().capitalize() if not name else f"{name} fit", "type": "line", "data": ends, "showSymbol": True, "symbolSize": 5,
                                "lineStyle": {"type": "dashed", "color": regression_color if len(sd) == 1 else fixed_color(i, color)},
                                "itemStyle": {"color": regression_color if len(sd) == 1 else fixed_color(i, color)},
                                "tooltip": {"formatter": f"Linear fit<br>slope {slope:.4g}<br>R² {r2:.3f}"}})
        ax = {"nameLocation": "middle", "nameGap": 30, "scale": True}
        tip = tooltip_fmt or js(
            "function(p){var d=p.value,e=Charmi.esc,X=" + _q(x_name or "x") + ",Y=" + _q(y_name or "y") + ";"
            "return '<b>'+e(d[3]||p.seriesName)+'</b><br>'+e(X)+': '+e(Charmi.fmt(d[0]).replace(/,/g,''))+'<br>'+e(Y)+': '+e(Charmi.fmt(d[1]))"
            + ("+(d[2]!=null?'<br>'+e(" + _q(size if isinstance(size, str) else "size") + ")+': '+e(Charmi.fmt(d[2])):'')" if size is not None else "") + "}")
        show_legend = legend and len(sd) > 1
        return {
            "tooltip": {"trigger": "item", "formatter": tip}, "grid": _grid(show_legend or bool(y_name), False),
            "xAxis": drop_none({"type": kind, "name": x_name or None, "min": x_min, "max": x_max, "splitLine": {"show": True},
                                "axisLabel": {"formatter": _PLAIN} if kind == "value" else None, **ax}),
            "yAxis": drop_none({"type": y_type, "name": y_name or None, "min": y_min, "max": y_max, "scale": True}),
            "series": out, **_legend(show_legend),
        }

    return finish(
        build, base, resolve=resolve, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
        text_input=text_input, text_placeholder=text_placeholder, text_label=text_label,
        number_input=number_input, number_min=number_min, number_max=number_max, number_step=number_step,
        number_default=number_default, number_label=number_label, number_unit=number_unit, js_data=("_scatterData", base),
    )


def _q(s: str) -> str:
    from .._serialize import dumps
    return dumps(str(s))


def _ols(pts: list[list]) -> tuple[list[list[float]], float, float] | None:
    if len(pts) < 2:
        return None
    a = np.array([p[:2] for p in pts], dtype=float)
    dx, dy = a[:, 0] - a[:, 0].mean(), a[:, 1] - a[:, 1].mean()
    sxx, syy, sxy = float(dx @ dx), float(dy @ dy), float(dx @ dy)
    if sxx == 0:
        return None
    b = sxy / sxx
    c = float(a[:, 1].mean() - b * a[:, 0].mean())
    lo, hi = float(a[:, 0].min()), float(a[:, 0].max())
    return [[lo, c + b * lo], [hi, c + b * hi]], b, (sxy**2 / (sxx * syy) if syy else 1.0)


def candlestick(
    data: Any, x: str | None = None, open: str = "open", high: str = "high", low: str = "low", close: str = "close", *,
    volume: str | None = None, up_color: str = "charmi:good", down_color: str = "charmi:bad", moving_averages: list[int] | None = None,
    zoom: bool = True, zoom_start: float = 0, zoom_end: float = 100,
    title: str = "", height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Open-high-low-close candles, with optional volume and moving averages.

    ::

        candlestick(df, "date", volume="volume", moving_averages=[5, 20])
    """
    df = as_frame(data)
    cats = labels(list(df.index) if x is None else pick(df, x))
    o, h, lo, c = (pick(df, k) for k in (open, high, low, close))
    style = {"color": up_color, "color0": down_color, "borderColor": up_color, "borderColor0": down_color}
    series: list[dict[str, Any]] = [{"name": "Price", "type": "candlestick", "data": [list(t) for t in zip(o, c, lo, h)], "itemStyle": style}]
    for i, w in enumerate(moving_averages or []):
        ma = column(df, close).rolling(w).mean().tolist()
        series.append({"name": f"{w}-period average", "type": "line", "data": ma, "showSymbol": False, "lineStyle": {"width": 1.5, "color": f"charmi:c{i}"}, "itemStyle": {"color": f"charmi:c{i}"}})
    x_ax: Any = {"type": "category", "data": cats, "axisLabel": {"hideOverlap": True}}
    y_ax: Any = {"type": "value", "scale": True}
    top = 40 if moving_averages else 16
    grid: Any = _grid(bool(moving_averages), zoom)
    if volume:
        v = [{"value": q, "itemStyle": {"color": up_color if b >= a else down_color, "opacity": 0.5}} for q, a, b in zip(clean(pick(df, volume)), o, c)]
        series.append({"name": "Volume", "type": "bar", "data": v, "xAxisIndex": 1, "yAxisIndex": 1})
        grid = [{"left": 60, "right": 24, "top": top, "height": "60%"}, {"left": 60, "right": 24, "top": "76%", "bottom": 60 if zoom else 28}]
        x_ax = [{**x_ax, "axisLabel": {"show": False}}, {**x_ax, "gridIndex": 1}]
        y_ax = [y_ax, {"type": "value", "gridIndex": 1, "splitNumber": 2, "axisLabel": {"formatter": js("function(v){return v>=1e6?v/1e6+'M':v>=1e3?v/1e3+'k':v}")}}]
    opt = {"tooltip": {"trigger": "axis", "axisPointer": {"type": "cross"}, "valueFormatter": FMT}, "grid": grid, "xAxis": x_ax, "yAxis": y_ax, "series": series,
           "axisPointer": {"link": [{"xAxisIndex": "all"}]}, **_legend(bool(moving_averages), data=[s["name"] for s in series if s["type"] == "line"])}
    if zoom:
        idx = [0, 1] if volume else [0]
        opt["dataZoom"] = [{"type": "slider", "xAxisIndex": idx, "start": zoom_start, "end": zoom_end, "bottom": 6, "height": 22},
                           {"type": "inside", "xAxisIndex": idx, "start": zoom_start, "end": zoom_end}]
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)
