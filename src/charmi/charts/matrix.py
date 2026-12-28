"""Colour-encoded grids: heatmap and calendar."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .._data import as_frame, axis_type, column, is_frame, labels, values
from .._serialize import clean, dumps, js
from ._common import drop_none, finish


def _ramp(low: str | None, mid: str | None, high: str | None, colors: Any, diverging: bool) -> Any:
    if colors is not None:
        return {"sequential": "charmi:seq", "diverging": "charmi:div"}.get(colors, colors) if isinstance(colors, str) else colors
    if low or high:
        return [c for c in (low or "charmi:surface", mid, high or "charmi:accent") if c]
    return "charmi:div" if diverging else "charmi:seq"


def read_matrix(fn: str, m: Any, x: Any, y: Any, value: str | None) -> tuple[list[str], list[str], np.ndarray]:
    """A matrix, a wide table, or a long table (with ``value``) as ``(x labels, y labels, rows)``."""
    if is_frame(m):
        df = as_frame(m)
        if value is not None:
            for c in (x, y, value):
                column(df, c)
            if df.duplicated([x, y]).any():
                raise ValueError(f"{fn}(): several rows share the same {x!r} and {y!r}; aggregate first")
            xs, ys = (sorted(u) if axis_type(u) != "category" else u for u in (list(pd.unique(df[x])), list(pd.unique(df[y]))))
            df = df.pivot(index=y, columns=x, values=value).reindex(index=ys, columns=xs)
            return labels(list(df.columns)), labels(list(df.index)), df.to_numpy(dtype=float, na_value=np.nan)
        a = df.to_numpy(dtype=float, na_value=np.nan)
        xl, yl = labels(list(df.columns)), labels(list(df.index))
    else:
        a = np.array([[np.nan if v is None else v for v in r] for r in m], dtype=float)
        xl, yl = [str(i) for i in range(a.shape[1])], [str(i) for i in range(a.shape[0])]
    xl, yl = labels(values(x)) if x is not None else xl, labels(values(y)) if y is not None else yl
    if a.shape != (len(yl), len(xl)):
        raise ValueError(f"{fn}(): data has {a.shape[0]} rows and {a.shape[1]} columns, but there are {len(yl)} y labels and {len(xl)} x labels")
    return xl, yl, a


def heatmap(
    data: Any = None, x: Any = None, y: Any = None, value: str | None = None, *,
    dropdown: dict | None = None, dropdown_label: str = "Dataset", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Dataset",
    colors: str | list[str] | None = None, color_low: str | None = None, color_mid: str | None = None, color_high: str | None = None,
    invert_scale: bool = False, value_min: float | None = None, value_max: float | None = None,
    show_labels: bool | None = None, label_fmt: Any = None, label_color: str | None = None,
    x_rotate: float = 0, x_name: str = "", y_name: str = "",
    title: str = "", height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Heatmap of a matrix, or of a long table.

    ::

        heatmap(df.corr(numeric_only=True))              # columns across, index down
        heatmap([[1, 2], [3, 4]], x=["a", "b"], y=["c", "d"])
        heatmap(df, "month", "station", "ozone")         # long format
        heatmap(slider={"2022": m22, "2023": m23})

    Data on both sides of zero gets a diverging scale centred on zero; anything else a sequential one.
    Choose with ``colors="sequential"``, ``"diverging"`` or a list of colours. With a control, all
    views share one colour scale so they can be compared. ``show_labels=None`` prints values when
    there are at most 150 cells.
    """
    def grid(m: Any) -> tuple[list[str], list[str], np.ndarray]:
        return read_matrix("heatmap", m, x, y, value)

    views = next((list(m.values()) for m in (dropdown, tabs, slider) if m), [data])
    if views[0] is None:
        raise ValueError("heatmap(): no data")
    finite = np.concatenate([a[np.isfinite(a)] for *_, a in map(grid, views)])
    lo, hi = (float(finite.min()), float(finite.max())) if len(finite) else (0.0, 1.0)
    diverging = colors == "diverging" or (colors is None and not (color_low or color_high) and lo < 0 < hi)
    if diverging:
        lo, hi = -max(abs(lo), abs(hi)), max(abs(lo), abs(hi))
    lo, hi = value_min if value_min is not None else lo, value_max if value_max is not None else hi
    if lo == hi:
        hi = lo + 1
    ramp = _ramp(color_low, color_mid, color_high, colors, diverging)
    dec = int(min(12, max(0, 2 - np.floor(np.log10(hi - lo)))))  # the same number of decimals in every cell

    def build(m: Any) -> dict[str, Any]:
        xl, yl, a = grid(m)
        cells = [[c, r, None if not np.isfinite(v) else float(v)] for r, line in enumerate(a) for c, v in enumerate(line)]
        text = len(cells) <= 150 if show_labels is None else show_labels
        return {
            "tooltip": {"position": "top", "formatter": js(
                f"(function(X,Y){{return function(p){{var e=Charmi.esc;return e(Y[p.value[1]])+' · '+e(X[p.value[0]])+'<br><b>'+Charmi.fmt(p.value[2])+'</b>'}}}})({dumps(xl)},{dumps(yl)})")},
            "grid": {"left": 8, "right": 16, "top": 28 if y_name else 8, "bottom": 58, "outerBoundsMode": "same", "outerBoundsContain": "all"},
            "xAxis": drop_none({"type": "category", "data": xl, "name": x_name or None, "nameLocation": "middle", "nameGap": 30,
                                "axisLabel": {"rotate": x_rotate, "hideOverlap": True}, "axisLine": {"show": False}}),
            "yAxis": drop_none({"type": "category", "data": yl, "name": y_name or None, "nameLocation": "start", "inverse": True, "axisLine": {"show": False}}),
            "visualMap": {"min": lo, "max": hi, "calculable": True, "orient": "horizontal", "left": "center", "bottom": 0, "itemWidth": 14, "itemHeight": 160,
                          "precision": 0 if hi - lo >= 20 else 2 if hi - lo >= 0.1 else 6,
                          "inRange": {"color": list(reversed(ramp)) if invert_scale and isinstance(ramp, list) else ramp}, **({"inverse": True} if invert_scale else {})},
            "series": [{
                "name": title, "type": "heatmap", "data": cells, "progressive": 4000,
                "itemStyle": {"borderColor": "charmi:surface", "borderWidth": 1 if len(cells) <= 2500 else 0, "borderRadius": 3 if len(cells) <= 400 else 0},
                "label": drop_none({"show": text, "color": label_color, "fontSize": 11,
                                    "formatter": label_fmt or js(f"function(p){{return p.value[2]==null?'':p.value[2].toFixed({dec})}}")}),
                "emphasis": {"itemStyle": {"borderColor": "charmi:text", "borderWidth": 1}},
            }],
        }

    return finish(build, data, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def calendar_heatmap(
    data: Any = None, date: Any = None, value: Any = None, *, year: int | None = None,
    dropdown: dict | None = None, dropdown_label: str = "Year", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Year",
    colors: str | list[str] | None = None, color_empty: str = "charmi:empty", color_low: str | None = None, color_high: str | None = None,
    value_min: float | None = None, value_max: float | None = None,
    title: str = "", height: Any = None, col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """One cell per day, one band per year.

    ::

        calendar_heatmap(df, "date", "commits")
        calendar_heatmap(series_with_datetime_index)
        calendar_heatmap({"2024-01-01": 5, "2024-01-02": 12}, year=2024)
    """
    if isinstance(date, int) and year is None:  # calendar_heatmap(data, 2024)
        year, date = date, None

    def series(d: Any) -> pd.Series:
        if is_frame(d):
            df = as_frame(d)
            s = pd.Series(column(df, value).to_numpy() if value else df.iloc[:, -1].to_numpy(), index=pd.to_datetime(column(df, date) if date else df.index))
        else:
            pairs = list(d.items() if isinstance(d, dict) else d)
            s = pd.Series([v for _, v in pairs], index=pd.to_datetime([k for k, _ in pairs]))
        s = pd.to_numeric(s).dropna()
        if s.index.normalize().duplicated().any():
            raise ValueError("calendar_heatmap(): several values fall on the same day; aggregate first, for example with .resample('D').sum()")
        return s

    def years(s: pd.Series) -> list[int]:
        return [year] if year else sorted({int(y) for y in s.index.year})

    views = next((list(m.values()) for m in (dropdown, tabs, slider) if m), [data])
    if views[0] is None:
        raise ValueError("calendar_heatmap(): no data")
    all_s = [series(v) for v in views]
    if not any(len(s) for s in all_s):
        raise ValueError("calendar_heatmap(): no values")
    lo = value_min if value_min is not None else min(min(float(s.min()) for s in all_s if len(s)), 0)
    hi = value_max if value_max is not None else max(float(s.max()) for s in all_s if len(s))
    n_bands = max(len(years(s)) for s in all_s)
    diverging = colors == "diverging" or (colors is None and not (color_low or color_high) and lo < 0 < hi)
    if diverging and value_min is None and value_max is None:
        lo, hi = -max(-lo, hi), max(-lo, hi)
    if hi == lo:
        hi = lo + 1

    def build(d: Any) -> dict[str, Any]:
        s = series(d)
        ys = years(s)
        cal = [{
            "top": 28 + i * 148, "left": 72, "right": 12, "cellSize": ["auto", 15], "range": str(y),
            "itemStyle": {"color": color_empty, "borderColor": "charmi:surface", "borderWidth": 2}, "splitLine": {"show": False},
            "dayLabel": {"firstDay": 1, "nameMap": ["", "Mon", "", "Wed", "", "Fri", ""], "color": "charmi:muted", "fontSize": 10},
            "monthLabel": {"color": "charmi:muted", "fontSize": 10}, "yearLabel": {"show": True, "color": "charmi:text_dim", "fontSize": 14, "margin": 34},
        } for i, y in enumerate(ys)]
        return {
            "tooltip": {"formatter": js("function(p){return p.value[0]+'<br><b>'+Charmi.fmt(p.value[1])+'</b>'}")},
            "visualMap": {"min": lo, "max": hi, "orient": "horizontal", "left": "center", "top": 14 + n_bands * 148, "itemWidth": 12, "itemHeight": 120,
                          "calculable": True, "inRange": {"color": _ramp(color_low, None, color_high, colors, diverging)}},
            "calendar": cal,
            "series": [{"type": "heatmap", "coordinateSystem": "calendar", "calendarIndex": i, "itemStyle": {"borderRadius": 3},
                        "data": [[t.strftime("%Y-%m-%d"), clean(v)] for t, v in s[s.index.year == y].items()]} for i, y in enumerate(ys)],
        }

    return finish(build, data, title=title, height=height or f"{n_bands * 148 + 60}px", col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)
