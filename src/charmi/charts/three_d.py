"""3D charts, drawn with WebGL by ECharts GL. Drag to rotate, click and scroll to zoom."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .._data import as_frame, axis_type, is_frame, labels, pick, values
from .._serialize import clean, dumps, js
from ._common import drop_none, finish, series_color
from ._common import legend as _legend
from .matrix import read_matrix

VIRIDIS = ["#440154", "#414487", "#2a788e", "#22a884", "#7ad151", "#fde725"]


def _ramp(colors: str | list[str] | None) -> Any:
    if isinstance(colors, (list, tuple)):
        return list(colors)
    named = {"sequential": "charmi:seq", "diverging": "charmi:div", "viridis": VIRIDIS}
    if colors is not None and colors not in named:
        raise ValueError(f"colors must be a list of colours or one of {sorted(named)}, got {colors!r}")
    return named[colors or "viridis"]


def _axis(name: str, kind: str = "value", **kw: Any) -> dict[str, Any]:
    return {
        "type": kind, "name": name, "nameGap": 22, "nameTextStyle": {"color": "charmi:text_dim", "fontSize": 13},
        "axisLabel": {"color": "charmi:text_dim", "fontSize": 11, "margin": 8}, "axisLine": {"lineStyle": {"color": "charmi:muted", "width": 1}},
        "axisTick": {"show": False}, "splitLine": {"lineStyle": {"color": "charmi:border", "width": 1}}, **kw,
    }


def _scene(rotate: bool, distance: float, alpha: float, beta: float, box: tuple[float, float, float], shadows: bool = False, bar: bool = False) -> dict[str, Any]:
    return {
        "boxWidth": box[0], "boxDepth": box[1], "boxHeight": box[2], "environment": "none", "right": 56 if bar else 0,  # room for the colour bar
        "axisPointer": {"lineStyle": {"color": "charmi:muted"}, "label": {"textStyle": {"color": "charmi:text"}}},
        "viewControl": {"autoRotate": rotate, "autoRotateSpeed": 8, "autoRotateAfterStill": 4, "distance": distance, "alpha": alpha, "beta": beta, "center": [0, -16, 0],
                        "minDistance": 60, "maxDistance": 500},
        "light": {"main": {"intensity": 1.0, "shadow": shadows, "shadowQuality": "high", "alpha": 40, "beta": 30}, "ambient": {"intensity": 0.45}},
    }


def _color_bar(lo: float, hi: float, ramp: Any, dim: int, show: bool, name: str = "") -> dict[str, Any]:
    span = hi - lo
    return {"show": show, "type": "continuous", "min": lo, "max": hi, "dimension": dim, "calculable": True, "right": 0, "top": "middle", "itemHeight": 150, "itemWidth": 12,
            "precision": 0 if span >= 20 else 2 if span >= 0.1 else 6, "inRange": {"color": ramp}, **({"text": [name, ""]} if name else {})}


def _limits(v: list[float]) -> tuple[float, float]:
    a = np.asarray([q for q in v if q is not None], dtype=float)
    a = a[np.isfinite(a)]
    if not len(a):
        raise ValueError("no numeric values to colour by")
    lo, hi = float(a.min()), float(a.max())
    return (lo, hi) if hi > lo else (lo, lo + 1)


def _round_out(lo: float, hi: float) -> tuple[float, float]:
    step = 10 ** np.floor(np.log10(hi - lo)) / 2
    return float(f"{np.floor(lo / step) * step:.6g}"), float(f"{np.ceil(hi / step) * step:.6g}")


def _tip(names: list[str]) -> Any:
    """Tooltip listing the first values of a point, with an optional heading in ``name``."""
    return js(f"(function(N){{return function(p){{var e=Charmi.esc,v=p.value;return (p.name||p.seriesName?'<b>'+e(p.name||p.seriesName)+'</b><br>':'')"
              f"+N.map(function(n,i){{return e(n)+': '+e(Charmi.fmt(v[i]))}}).join('<br>')}}}})({dumps(names)})")


def surface(
    data: Any = None, x: Any = None, y: Any = None, *,
    points: int = 60,
    dropdown: dict | None = None, dropdown_label: str = "Surface", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Step",
    colors: str | list[str] | None = None, wireframe: bool = True, opacity: float = 1, show_scale: bool = True,
    x_name: str = "x", y_name: str = "y", z_name: str = "z", z_min: float | None = None, z_max: float | None = None,
    rotate: bool = False, distance: float = 205, alpha: float = 28, beta: float = 35, box: tuple[float, float, float] = (100, 100, 60),
    title: str = "", height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """A surface from a function or a grid of heights.

    ::

        surface(lambda x, y: np.sin(x) * np.cos(y), x=(-3, 3), y=(-3, 3))
        surface(heights)                          # matrix: rows run along y, columns along x
        surface(heights, x=longitudes, y=latitudes)
        surface(slider={"t=0": f0, "t=1": f1}, x=(-3, 3), y=(-3, 3))

    A function receives NumPy arrays. With a function, ``x`` and ``y`` are ``(from, to)`` ranges sampled at
    ``points`` positions, or the positions themselves. With a control, all views share one colour scale.
    """
    def positions(p: Any, n: int, axis: str) -> np.ndarray:
        if p is None:
            return np.arange(n, dtype=float)
        a = np.asarray(values(p), dtype=float)
        if len(a) != n:
            raise ValueError(f"surface(): the grid has {n} {'columns' if axis == 'x' else 'rows'} but {axis} has {len(a)} values")
        return a

    def span(p: Any) -> np.ndarray:
        if p is None:
            p = (-5, 5)
        return np.linspace(p[0], p[1], points) if isinstance(p, tuple) and len(p) == 2 else np.asarray(values(p), dtype=float)

    def grid(d: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        if callable(d):
            xs, ys = span(x), span(y)
            gx, gy = np.meshgrid(xs, ys)
            return xs, ys, np.broadcast_to(np.asarray(d(gx, gy), dtype=float), gx.shape)
        if d is None:
            raise ValueError("surface(): pass a function or a grid of heights")
        z = as_frame(d).to_numpy(dtype=float, na_value=np.nan) if is_frame(d) else np.asarray(d, dtype=float)
        if z.ndim != 2:
            raise ValueError(f"surface(): expected a 2D grid of heights, got {z.ndim} dimension(s)")
        return positions(x, z.shape[1], "x"), positions(y, z.shape[0], "y"), z

    menu = dropdown or tabs or slider
    grids = {k: grid(v) for k, v in menu.items()} if menu else {"": grid(data)}
    lo, hi = _limits(np.concatenate([g[2].ravel() for g in grids.values()]).tolist())
    ramp = _ramp(colors)
    if ramp == "charmi:div":
        lo, hi = -max(-lo, hi), max(-lo, hi)

    z_lo, z_hi = _round_out(lo, hi) if menu else (None, None)  # the axis stands still between views

    def build(g: Any) -> dict[str, Any]:
        xs, ys, z = g
        sig = lambda v: float(f"{v:.6g}")  # noqa: E731  float noise only makes the file bigger
        pts = [[sig(a), sig(b), sig(z[j, i]) if np.isfinite(z[j, i]) else None] for j, b in enumerate(ys) for i, a in enumerate(xs)]
        return {
            "tooltip": {"formatter": _tip([x_name, y_name, z_name])}, "visualMap": _color_bar(lo, hi, ramp, 2, show_scale),
            "xAxis3D": _axis(x_name, min="dataMin", max="dataMax"), "yAxis3D": _axis(y_name, min="dataMin", max="dataMax"),
            "zAxis3D": drop_none(_axis(z_name, min=z_min if z_min is not None else z_lo, max=z_max if z_max is not None else z_hi)),
            "grid3D": _scene(rotate, distance, alpha, beta, box, bar=show_scale),
            "series": [{"type": "surface", "name": title or z_name, "data": pts, "dataShape": [len(ys), len(xs)], "shading": "lambert",
                        "wireframe": {"show": wireframe, "lineStyle": {"color": "rgba(0,0,0,0.12)", "width": 1}}, "itemStyle": {"opacity": opacity}}],
        }

    kw = {k: grids for k, on in (("dropdown", dropdown), ("tabs", tabs), ("slider", slider)) if on}
    return finish(build, grids.get(""), title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown_label=dropdown_label, slider_label=slider_label, **kw)


def _xyz(fn: str, data: Any, x: Any, y: Any, z: Any) -> tuple[pd.DataFrame | None, list, list, list, list[str]]:
    """``(df, "a", "b", "c")`` or three sequences."""
    if data is not None and is_frame(data):
        df = as_frame(data)
        if x is None or y is None or z is None:
            raise ValueError(f"{fn}(): with a DataFrame, name the x, y and z columns")
        cols = [pick(df, c) for c in (x, y, z)]
        return df, *cols, [str(c) if isinstance(c, str) else d for c, d in zip((x, y, z), "xyz")]
    seqs = [s for s in (data, x, y, z) if s is not None]
    if len(seqs) != 3:
        raise ValueError(f"{fn}(): pass a DataFrame and three column names, or x, y and z values")
    a, b, c = map(values, seqs)
    if not len(a) == len(b) == len(c):
        raise ValueError(f"{fn}(): x, y and z have {len(a)}, {len(b)} and {len(c)} values")
    return None, a, b, c, ["x", "y", "z"]


def scatter3d(
    data: Any = None, x: Any = None, y: Any = None, z: Any = None, *,
    by: str | None = None, color_by: Any = None, size: Any = None, label: Any = None,
    color: str | list[str] | None = None, colors: str | list[str] | None = None, symbol_size: float = 9, size_range: tuple[float, float] = (6, 30), opacity: float = 0.85,
    x_name: str = "", y_name: str = "", z_name: str = "",
    rotate: bool = False, distance: float = 235, alpha: float = 22, beta: float = 35, box: tuple[float, float, float] = (100, 100, 80),
    title: str = "", legend: bool = True, height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Points in space.

    ::

        scatter3d(xs, ys, zs)
        scatter3d(df, "lon", "lat", "height", by="station")       # a colour per group
        scatter3d(df, "x", "y", "z", color_by="speed", size="mass")  # a colour scale
    """
    df, xs, ys, zs, names = _xyz("scatter3d", data, x, y, z)
    if by is not None and (df is None or color_by is not None):
        raise ValueError("scatter3d(): by= needs a DataFrame, and cannot be combined with color_by=")
    shade = pick(df, color_by) if color_by is not None else None
    sizes = pick(df, size) if size is not None else None
    tags = labels(pick(df, label)) if label is not None else None
    keys = labels(pick(df, by)) if by else [""] * len(xs)
    names = [a or b for a, b in zip((x_name, y_name, z_name), names)]
    tip = [*names, *([color_by if isinstance(color_by, str) else "colour"] if shade is not None else [])]
    s_lo, s_hi = _limits(sizes) if sizes is not None else (0.0, 1.0)

    def point(i: int) -> dict[str, Any] | None:
        v = clean([xs[i], ys[i], zs[i], *([shade[i]] if shade is not None else [])])
        if any(q is None for q in v[:3]):
            return None
        d: dict[str, Any] = {"value": v}
        if tags:
            d["name"] = tags[i]
        if sizes is not None:
            q = clean(sizes[i])
            d["symbolSize"] = size_range[0] + (size_range[1] - size_range[0]) * (max(0.0, ((q if q is not None else s_lo) - s_lo) / (s_hi - s_lo))) ** 0.5
        return d

    groups = list(dict.fromkeys(keys))
    series = []
    for i, g in enumerate(groups):
        pts = [p for p in (point(j) for j, k in enumerate(keys) if k == g) if p]
        if tags is None and sizes is None:
            pts = [p["value"] for p in pts]
        series.append({"type": "scatter3D", "name": g, "data": pts, "symbolSize": symbol_size,
                       "itemStyle": drop_none({"opacity": opacity, "color": series_color(i, color) or (None if shade is not None else f"charmi:c{i}")}),
                       "emphasis": {"label": {"show": False}}})
    show = legend and len(groups) > 1
    opt = {
        "tooltip": {"formatter": _tip(tip)}, **_legend(show), "grid3D": _scene(rotate, distance, alpha, beta, box, bar=shade is not None), "series": series,
        **{f"{a}Axis3D": _axis(n, "value" if axis_type(v) == "value" else "category" if axis_type(v) == "category" else "time",
                               **({"scale": True} if axis_type(v) != "category" else {"data": list(dict.fromkeys(labels(v)))}))
           for a, n, v in zip("xyz", names, (xs, ys, zs))},
    }
    if shade is not None:
        lo, hi = _limits(shade)
        opt["visualMap"] = _color_bar(lo, hi, _ramp(colors), 3, True, color_by if isinstance(color_by, str) else "")
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)


def line3d(
    data: Any = None, x: Any = None, y: Any = None, z: Any = None, *,
    by: str | None = None, color_by: Any = None, color: str | list[str] | None = None, colors: str | list[str] | None = None, line_width: float = 4,
    x_name: str = "", y_name: str = "", z_name: str = "",
    rotate: bool = False, distance: float = 235, alpha: float = 22, beta: float = 35, box: tuple[float, float, float] = (100, 100, 80),
    title: str = "", legend: bool = True, height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """A path through space: trajectories, orbits, soundings.

    ::

        line3d(xs, ys, zs)
        line3d(df, "x", "y", "z", by="flight")
        line3d(df, "x", "y", "z", color_by="time")    # colour along the path
    """
    df, xs, ys, zs, names = _xyz("line3d", data, x, y, z)
    if by is not None and df is None:
        raise ValueError("line3d(): by= needs a DataFrame")
    shade = pick(df, color_by) if color_by is not None else None
    keys = labels(pick(df, by)) if by else [""] * len(xs)
    names = [a or b for a, b in zip((x_name, y_name, z_name), names)]
    rows = clean([list(r) for r in zip(xs, ys, zs, *([shade] if shade is not None else []))])
    groups = list(dict.fromkeys(keys))
    show = legend and len(groups) > 1
    opt = {
        "tooltip": {"show": False}, **_legend(show), "grid3D": _scene(rotate, distance, alpha, beta, box, bar=shade is not None),
        "series": [{"type": "line3D", "name": g, "data": [r for r, k in zip(rows, keys) if k == g],
                    "lineStyle": drop_none({"width": line_width, "opacity": 1, "color": series_color(i, color) or (None if shade is not None else f"charmi:c{i}")}),
                    # The legend reads its swatch from itemStyle.
                    "itemStyle": {"color": series_color(i, color) or f"charmi:c{i}"}} for i, g in enumerate(groups)],
        **{f"{a}Axis3D": _axis(n, scale=True) for a, n in zip("xyz", names)},
    }
    if shade is not None:
        lo, hi = _limits(shade)
        opt["visualMap"] = _color_bar(lo, hi, _ramp(colors), 3, True, color_by if isinstance(color_by, str) else "")
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)


def bar3d(
    data: Any = None, x: Any = None, y: Any = None, value: str | None = None, *,
    dropdown: dict | None = None, dropdown_label: str = "Dataset", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Dataset",
    colors: str | list[str] | None = None, bar_size: float | None = None, bevel: float = 0.25, opacity: float = 1, show_scale: bool = True,
    x_name: str = "", y_name: str = "", z_name: str = "",
    rotate: bool = False, distance: float = 225, alpha: float = 32, beta: float = 38, box: tuple[float, float, float] | None = None,
    title: str = "", height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Columns standing on a grid. Takes the same data as :func:`heatmap`.

    ::

        bar3d(matrix, x=months, y=stations)
        bar3d(df, "month", "station", "rain")

    A heatmap of the same data is easier to read exactly; use this when the overall shape is the message.
    """
    menu = dropdown or tabs or slider
    if menu is None and data is None:
        raise ValueError("bar3d(): no data")
    views: dict[Any, Any] = {k: read_matrix("bar3d", v, x, y, value) for k, v in (menu or {"": data}).items()}
    lo, hi = _limits(np.concatenate([a.ravel() for *_, a in views.values()]).tolist())
    ramp = _ramp(colors)
    if ramp == "charmi:div":
        lo, hi = -max(-lo, hi), max(-lo, hi)

    def build(v: Any) -> dict[str, Any]:
        xl, yl, a = v
        cells = [[c, r, float(q)] for r, row in enumerate(a) for c, q in enumerate(row) if np.isfinite(q)]
        w, d = (box[0], box[1]) if box else (110 * min(1.6, max(1, len(xl) / len(yl))) ** 0.5, 110 / min(1.6, max(1, len(xl) / len(yl))) ** 0.5)
        size = bar_size or min(w / len(xl), d / len(yl)) * 0.7
        return {
            "tooltip": {"formatter": js(f"(function(X,Y){{return function(p){{var e=Charmi.esc;return e(Y[p.value[1]])+' · '+e(X[p.value[0]])+'<br><b>'+Charmi.fmt(p.value[2])+'</b>'}}}})({dumps(xl)},{dumps(yl)})")},
            "visualMap": _color_bar(lo, hi, ramp, 2, show_scale),
            "xAxis3D": _axis(x_name, "category", data=xl), "yAxis3D": _axis(y_name, "category", data=yl),
            "zAxis3D": _axis(z_name, **(dict(zip(("min", "max"), _round_out(min(lo, 0), hi))) if menu else {})),
            "grid3D": _scene(rotate, distance, alpha, beta, box or (w, d, 60), shadows=True, bar=show_scale),
            "series": [{"type": "bar3D", "name": title or z_name, "data": cells, "shading": "lambert", "barSize": size, "bevelSize": bevel, "bevelSmoothness": 2,
                        "itemStyle": {"opacity": opacity}, "label": {"show": False}, "emphasis": {"label": {"show": False}}}],
        }

    kw = {k: views for k, on in (("dropdown", dropdown), ("tabs", tabs), ("slider", slider)) if on}
    return finish(build, views.get(""), title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown_label=dropdown_label, slider_label=slider_label, **kw)


__all__ = ["bar3d", "line3d", "scatter3d", "surface"]
