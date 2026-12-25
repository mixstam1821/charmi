"""Distributions: histogram, boxplot, violin."""

from __future__ import annotations

from typing import Any

import numpy as np

from .._data import as_frame, axis_type, column, is_frame, labels, numbers, numeric_columns, pick
from .._serialize import js
from ..blocks import Chart
from ._common import FMT, drop_none, finish


def _kde(vals: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Gaussian kernel density with Silverman's bandwidth."""
    sd = vals.std(ddof=1) if len(vals) > 1 else 0.0
    if sd == 0:
        return np.zeros_like(at)
    if len(vals) > 5000:  # quantiles describe the same distribution at a fraction of the cost
        n, vals = len(vals), np.quantile(vals, np.linspace(0, 1, 5000))
    else:
        n = len(vals)
    bw = 1.06 * sd * n ** -0.2
    return np.exp(-0.5 * ((at[:, None] - vals[None, :]) / bw) ** 2).sum(1) / (len(vals) * bw * np.sqrt(2 * np.pi))


def histogram(
    data: Any = None, column: str | None = None, *,
    # one control
    dropdown: dict | list | None = None, dropdown_label: str = "Dataset",
    tabs: dict | list | None = None,
    slider: dict | list | None = None, slider_label: str = "Dataset",
    number_input: str | bool | None = None, number_min: float = 2, number_max: float = 50, number_step: float = 1,
    number_default: float = 10, number_label: str = "Bins", number_unit: str = "",
    # bins
    bins: int | str | list[float] = "auto", bin_width: float | None = None, density: bool = False,
    # style
    color: str | None = None, border_color: str | None = None, bar_gap: str = "2%",
    kde: bool = False, kde_color: str = "charmi:c1", mark_mean: bool = False, mark_median: bool = False,
    # axes
    x_name: str = "", y_name: str = "", y_formatter: Any = None, x_rotate: float = 0,
    # chart
    title: str = "", height: Any = "420px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Histogram of raw values, with optional density curve and mean/median lines.

    ::

        histogram(df, "temperature", bins=30, kde=True, mark_mean=True)
        histogram(values, number_input=True)               # a stepper for the number of bins
        histogram(df, tabs=["temperature", "humidity"])
        histogram(values, bins=[0, 18, 35, 65, 100])       # your own edges

    ``bins`` is a number, a list of edges, or a NumPy rule such as ``"auto"`` or ``"fd"``.
    Missing values are ignored.
    """
    df = as_frame(data) if data is not None and is_frame(data) else None
    if df is not None:
        base = pick(df, column if column is not None else numeric_columns(df)[0])
        x_name = x_name or (str(column) if column is not None else "")
    else:
        base = data

    def build(vals: Any, nb: int | None = None) -> dict[str, Any]:
        if vals is None:
            raise ValueError("histogram(): no data")
        v = np.asarray(numbers(vals))
        if not len(v):
            raise ValueError("histogram(): no numeric values left after dropping missing ones")
        if nb is not None:
            edges = np.histogram_bin_edges(v, nb)
        elif bin_width:
            lo = np.floor(v.min() / bin_width) * bin_width
            edges = lo + bin_width * np.arange(int(np.floor((v.max() - lo) / bin_width)) + 2)
        elif isinstance(bins, str):
            edges = np.histogram_bin_edges(v, bins)
            if len(edges) > 201:  # a few extreme outliers can ask for millions of bins
                edges = np.histogram_bin_edges(v, 200)
        else:
            edges = np.histogram_bin_edges(v, bins)
        counts, edges = np.histogram(v, edges)
        width = np.diff(edges)
        heights = counts / (counts.sum() * width) if density and counts.sum() else counts
        # As many decimals as it takes to tell neighbouring edges apart.
        dec = next((d for d in range(12) if np.allclose(np.round(edges, d), edges, atol=width.min() * 0.02)), 12)
        names = [f"{a:.{dec}f} – {b:.{dec}f}" for a, b in zip(edges, edges[1:])]

        def where(q: float) -> float:
            """Position of a value on the category axis, whose ticks sit at bin centres."""
            return float(np.interp(q, edges, np.arange(len(edges)) - 0.5))

        # Category axes cannot hold a mark between two bins, so marks and curve use a hidden numeric axis.
        hidden = {"type": "value", "show": False, "min": -0.5, "max": len(counts) - 0.5}
        series: list[dict[str, Any]] = [{
            "name": "Density" if density else "Count", "type": "bar", "data": heights.tolist(), "barCategoryGap": bar_gap,
            "itemStyle": drop_none({"color": color, "borderColor": border_color, "borderRadius": [2, 2, 0, 0]})}]
        marks = []
        for on, name, q, c in ((mark_mean, "Mean", v.mean(), "charmi:c1"), (mark_median, "Median", np.median(v), "charmi:c2")):
            if on:
                marks.append({"xAxis": where(q), "lineStyle": {"color": c, "width": 2, "type": "dashed"},
                              "label": {"formatter": f"{name} {q:.4g}", "color": "charmi:text", "position": "end"}})
        if len(marks) == 2 and v.mean() != np.median(v):  # keep the two labels apart
            left, right = (0, 1) if v.mean() < np.median(v) else (1, 0)
            marks[left]["label"]["align"], marks[right]["label"]["align"] = "right", "left"
        if kde or marks:
            grid = np.linspace(edges[0], edges[-1], 121)
            dens = _kde(v, grid) if kde else np.zeros(0)
            if kde and not density:
                dens = dens * len(v) * np.interp(grid, (edges[:-1] + edges[1:]) / 2, width)
            series.append(drop_none({
                "name": "Density curve", "type": "line", "xAxisIndex": 1, "smooth": True, "showSymbol": False, "z": 3,
                "data": [[where(float(g)), float(d)] for g, d in zip(grid, dens)], "tooltip": {"show": False},
                "lineStyle": {"color": kde_color, "width": 2.5}, "itemStyle": {"color": kde_color},
                "markLine": {"silent": True, "symbol": "none", "data": marks} if marks else None}))
        return {
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": FMT},
            "grid": {"left": 8, "right": 24, "top": 44 if marks or y_name else 18, "bottom": 8, "outerBoundsMode": "same", "outerBoundsContain": "all"},
            "xAxis": [drop_none({"type": "category", "data": names, "name": x_name or None, "nameLocation": "middle", "nameGap": 30,
                                 "axisLabel": {"rotate": x_rotate, "hideOverlap": True}}), hidden],
            "yAxis": drop_none({"type": "value", "name": y_name or None, "axisLabel": {"formatter": y_formatter} if y_formatter else None}),
            "series": series,
        }

    stepper = None
    if number_input is True:
        base_vals, number_input = base, None

        def stepper() -> Chart:
            ns = [round(number_min + i * number_step) for i in range(int((number_max - number_min) / number_step) + 1)]
            return Chart(options={str(n): build(base_vals, n) for n in ns}, title=title, height=height, col_span=col_span, control={
                "kind": "number", "snapshots": True, "label": number_label, "unit": number_unit,
                "min": number_min, "max": number_max, "step": number_step, "value": number_default})

    return finish(
        build, base, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
        resolve=lambda _, v: pick(df, v), dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
        number_input=number_input, number_min=number_min, number_max=number_max, number_step=number_step, number_default=number_default,
        number_label=number_label, number_unit=number_unit, js_data=("_histData", base), extra={"number_input=True": stepper},
    )


def boxplot(
    data: Any = None, x: str | None = None, y: str | None = None, *,
    groups: dict[str, Any] | None = None,
    # one control
    dropdown: dict | None = None, dropdown_label: str = "Group",
    tabs: dict | None = None,
    slider: dict | None = None, slider_label: str = "Scenario",
    # style
    box_color: str | None = None, border_color: str | None = None, outlier_color: str = "charmi:bad", outlier_size: float = 6,
    show_outliers: bool = True, iqr_factor: float = 1.5, violin: bool = False,
    # axes
    x_name: str = "", y_name: str = "", y_formatter: Any = None, split_area: bool = False,
    # chart
    title: str = "", height: Any = "460px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Box plots from raw values; ``violin=True`` adds the shape of each distribution.

    ::

        boxplot({"Control": a, "Treated": b})
        boxplot(df, "station", "ozone", violin=True)    # long format
        boxplot(df[["north", "south"]])                 # one box per numeric column
        boxplot(tabs={"Q1": {"A": a1, "B": b1}, "Q2": {"A": a2, "B": b2}})

    Whiskers end at the most extreme value within ``iqr_factor`` times the interquartile range of
    the box; values beyond are drawn as outliers. With ``show_outliers=False`` they span the full range.
    """
    def group(v: Any) -> dict[str, list[float]]:
        if is_frame(v):
            df = as_frame(v)
            if x is not None and y is not None:
                pairs = [(k, g[y]) for k, g in df.groupby(column(df, x), sort=axis_type(df[x].tolist()) != "category")]
                column(df, y)
                return dict(zip(labels([k for k, _ in pairs]), (numbers(g) for _, g in pairs)))
            return {str(c): numbers(df[c]) for c in ([y] if y else numeric_columns(df))}
        return {str(k): numbers(a) for k, a in v.items()}

    def build(raw: Any) -> dict[str, Any]:
        if raw is None:
            raise ValueError("boxplot(): no data")
        g = {k: np.sort(np.asarray(v)) for k, v in group(raw).items() if len(v)}
        if not g:
            raise ValueError("boxplot(): every group is empty")
        boxes, outliers = [], []
        for i, v in enumerate(g.values()):
            q1, med, q3 = np.quantile(v, [0.25, 0.5, 0.75])
            lo, hi = v[0], v[-1]
            if show_outliers:
                a, b = q1 - iqr_factor * (q3 - q1), q3 + iqr_factor * (q3 - q1)
                inside = v[(v >= a) & (v <= b)]
                lo, hi = inside[0], inside[-1]
                outliers += [[i, float(o)] for o in v[(v < a) | (v > b)]]
            boxes.append([float(q) for q in (lo, q1, med, q3, hi)])
        fill = box_color or "charmi:c0/0.25"
        line = border_color or "charmi:c0"
        series: list[dict[str, Any]] = []
        if violin:
            shapes = []
            for v in g.values():
                ys = np.linspace(v[0], v[-1], 60)
                d = _kde(v, ys)
                top = d.max() or 1
                shapes.append([[float(a), float(b / top)] for a, b in zip(ys, d)])
            series.append({
                "name": "Shape", "type": "custom", "silent": True, "z": 1, "data": [[i, s[0][0], s[-1][0]] for i, s in enumerate(shapes)],
                "encode": {"x": 0, "y": [1, 2]}, "itemStyle": {"color": line, "opacity": 0.22},
                "renderItem": js(
                    "(function(S){return function(p,api){var i=p.dataIndex,w=api.size([1,0])[0]*0.42,L=[],R=[];"
                    "S[i].forEach(function(q){var c=api.coord([i,q[0]]);L.push([c[0]-w*q[1],c[1]]);R.push([c[0]+w*q[1],c[1]])});"
                    "return{type:'polygon',shape:{points:L.concat(R.reverse())},style:{fill:api.visual('color'),opacity:0.22}}}})("
                    + _dump(shapes) + ")")})
        n = [len(v) for v in g.values()]
        series.append({"name": "Distribution", "type": "boxplot", "data": boxes, "boxWidth": [8, 26 if violin else 64], "z": 2,
                       "itemStyle": {"color": fill if not violin else "charmi:surface", "borderColor": line, "borderWidth": 2}})
        if outliers:
            series.append({"name": "Outliers", "type": "scatter", "data": outliers, "symbolSize": outlier_size, "z": 3,
                           "itemStyle": {"color": outlier_color, "opacity": 0.8}})
        return {
            "tooltip": {"trigger": "item", "formatter": js(
                "function(p){var f=Charmi.fmt,e=Charmi.esc;if(p.seriesType!=='boxplot')return e(p.name)+': '+f(p.value[1]);"
                "var d=p.data,N=" + _dump(n) + ";return '<b>'+e(p.name)+'</b> (n = '+N[p.dataIndex]+')<br>Upper whisker: '+f(d[4])+'<br>Q3: '+f(d[3])"
                "+'<br>Median: '+f(d[2])+'<br>Q1: '+f(d[1])+'<br>Lower whisker: '+f(d[0])}")},
            "grid": {"left": 8, "right": 24, "top": 40 if y_name else 18, "bottom": 8, "outerBoundsMode": "same", "outerBoundsContain": "all"},
            "xAxis": drop_none({"type": "category", "data": list(g), "name": x_name or None, "nameLocation": "middle", "nameGap": 30}),
            "yAxis": drop_none({"type": "value", "name": y_name or None, "scale": True, "splitArea": {"show": True} if split_area else None,
                                "axisLabel": {"formatter": y_formatter} if y_formatter else None}),
            "series": series,
        }

    return finish(
        build, data if data is not None else groups, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
    )


def _dump(v: Any) -> str:
    from .._serialize import dumps
    return dumps(v)
