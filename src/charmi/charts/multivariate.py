"""Several measures at once, or just one: radar, parallel coordinates, gauge."""

from __future__ import annotations

from typing import Any

from .._data import as_frame, axis_type, column, is_frame, labels, numeric_columns, pick, values
from .._serialize import clean, js
from ._common import drop_none, finish, series_color
from ._common import legend as _legend


def radar(
    data: Any = None, axes: list[str] | None = None, *, name: str | None = None, max_values: dict[str, float] | list[float] | None = None,
    dropdown: dict | None = None, dropdown_label: str = "View", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "View",
    area: bool = True, shape: str = "polygon", color: str | list[str] | None = None,
    title: str = "", legend: bool = True, height: Any = "460px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Radar chart: one polygon per item, one axis per measure.

    ::

        radar(df, name="model")                                   # numeric columns become axes
        radar({"A": [4, 3, 5], "B": [2, 5, 4]}, ["Speed", "Cost", "Range"])

    Each axis runs from zero to its largest value; set ``max_values`` for fixed limits.
    """
    def unpack(d: Any) -> tuple[list[str], dict[str, list]]:
        if d is None:
            raise ValueError("radar(): no data")
        if is_frame(d):
            df = as_frame(d)
            cols = axes or numeric_columns(df, [name] if name else [])
            names = labels(values(column(df, name)) if name else list(df.index))
            return [str(c) for c in cols], {n: list(r) for n, r in zip(names, df[cols].itertuples(index=False, name=None))}
        if not axes:
            raise ValueError("radar(): pass the axis names")
        return [str(a) for a in axes], {str(k): clean(values(v)) for k, v in d.items()}

    def build(d: Any) -> dict[str, Any]:
        ax, items = unpack(d)
        for k, v in items.items():
            if len(v) != len(ax):
                raise ValueError(f"radar(): {k!r} has {len(v)} values for {len(ax)} axes")
        limit = dict(zip(ax, max_values)) if isinstance(max_values, (list, tuple)) else (max_values or {})
        ind = [{"name": a, "max": limit.get(a) or (max((v[i] or 0 for v in clean(list(items.values()))), default=0) * 1.05 or 1)} for i, a in enumerate(ax)]
        show = legend and len(items) > 1
        # One series per item, so each gets a palette colour and its own legend entry.
        return {
            "tooltip": {"trigger": "item", "valueFormatter": js("function(v){return Charmi.fmt(v)}")}, **_legend(show),
            "radar": {"indicator": ind, "shape": shape, "radius": "68%", "center": ["50%", "54%" if show else "50%"], "axisLabel": {"show": False}},
            "series": [drop_none({"name": n, "type": "radar", "data": [{"name": n, "value": v}], "symbolSize": 6, "lineStyle": drop_none({"width": 2, "color": series_color(i, color)}),
                                  "itemStyle": {"color": series_color(i, color)} if series_color(i, color) else None, "areaStyle": {"opacity": 0.12} if area else None,
                                  "emphasis": {"focus": "self"}}) for i, (n, v) in enumerate(items.items())],
        }

    return finish(build, data, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def parallel(
    data: Any, axes: list[str] | None = None, *, by: str | None = None, opacity: float = 0.45, line_width: float = 1.5, smooth: bool = False,
    title: str = "", legend: bool = True, height: Any = "460px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Parallel coordinates: one line per row. Drag along an axis to filter.

    ::

        parallel(df, ["mpg", "power", "weight"], by="origin")
    """
    df = as_frame(data)
    cols = axes or numeric_columns(df, [by] if by else [])
    spec = []
    for i, c in enumerate(cols):
        v = pick(df, c)
        cat = axis_type(v) == "category"
        spec.append(drop_none({"dim": i, "name": str(c), "type": "category" if cat else "value", "data": list(dict.fromkeys(labels(v))) if cat else None,
                               "scale": None if cat else True, "splitLine": {"show": False}, "axisLine": {"show": True, "lineStyle": {"color": "charmi:muted"}},
                               "axisLabel": {"color": "charmi:text_dim"}, "nameTextStyle": {"color": "charmi:text", "align": "center"}}))
    rows = clean([list(r) for r in zip(*[labels(pick(df, c)) if s["type"] == "category" else pick(df, c) for c, s in zip(cols, spec)])])
    keys = labels(pick(df, by)) if by else [""] * len(rows)
    names = list(dict.fromkeys(keys))
    opt = {
        **_legend(legend and len(names) > 1),
        "parallelAxis": spec, "parallel": {"left": 56, "right": 64, "top": 74 if len(names) > 1 else 44, "bottom": 28},
        "series": [{"name": n or title or "Rows", "type": "parallel", "smooth": smooth, "data": [r for r, k in zip(rows, keys) if k == n],
                    "lineStyle": {"width": line_width, "opacity": opacity}, "inactiveOpacity": 0.04, "progressive": 500} for n in names],
    }
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)


def gauge(
    value: float | None = None, *, min_val: float = 0, max_val: float = 100, zones: list[dict] | None = None,
    dropdown: dict | None = None, dropdown_label: str = "KPI", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Scenario",
    unit: str = "", detail_fmt: Any = None, pointer_color: str | None = None,
    title: str = "", height: Any = "320px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """A dial for one number.

    ::

        gauge(72, unit="%", title="Capacity factor")
        gauge(tabs={"North": 72, "South": 54}, zones=[
            {"max": 40, "color": "#cf222e"}, {"max": 70, "color": "#bf8700"}, {"max": 100, "color": "#1a7f37"}])

    Without ``zones`` the dial fills up to the value. Zones colour the scale and the needle;
    each runs from the end of the previous one to its ``max``.
    """
    if max_val <= min_val:
        raise ValueError("gauge(): max_val must be larger than min_val")

    def build(v: Any) -> dict[str, Any]:
        if v is None:
            raise ValueError("gauge(): no value")
        v = clean(v)
        s: dict[str, Any] = {
            "type": "gauge", "min": min_val, "max": max_val, "startAngle": 210, "endAngle": -30, "radius": "100%", "center": ["50%", "60%"],
            "axisTick": {"show": False}, "splitLine": {"show": False}, "data": [{"value": v}], "title": {"show": False},
            "axisLabel": {"distance": 26 if zones else 24, "color": "charmi:muted", "fontSize": 11},
            "detail": {"formatter": detail_fmt or js("function(v){return Charmi.fmt(+v.toFixed(4))+" + _q(unit) + "}"),
                       "fontSize": 30, "fontWeight": 700, "offsetCenter": [0, "42%" if zones else "0%"], "valueAnimation": True, "color": "charmi:text"},
        }
        if zones:
            stops = [[min(1.0, max(0.0, (z["max"] - min_val) / (max_val - min_val))), z["color"]] for z in zones]
            needle = pointer_color or next((z["color"] for z in zones if v <= z["max"]), zones[-1]["color"])
            s.update(axisLine={"lineStyle": {"width": 14, "color": stops}}, pointer={"length": "62%", "width": 5, "itemStyle": {"color": needle}},
                     anchor={"show": True, "size": 12, "itemStyle": {"color": needle, "borderWidth": 0}})
        else:
            s.update(axisLine={"roundCap": True, "lineStyle": {"width": 14, "color": [[1, "charmi:grid"]]}}, pointer={"show": False},
                     progress={"show": True, "roundCap": True, "width": 14, "itemStyle": {"color": pointer_color or "charmi:c0"}}, splitNumber=4)
        return {"series": [s]}

    return finish(build, value, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def _q(s: str) -> str:
    from .._serialize import dumps
    return dumps(s)
