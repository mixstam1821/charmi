"""Parts of a whole: pie, funnel, treemap, sunburst."""

from __future__ import annotations

from typing import Any

from .._data import as_frame, is_frame, nest, numeric_columns, pick
from .._data import labels as to_labels
from .._data import values as to_values
from .._serialize import clean, js
from ._common import at, drop_none, finish
from ._common import legend as _legend


def _named(fn: str, data: Any, names: Any, vals: Any) -> tuple[Any, list[str] | None, Any]:
    """Resolve ``(df, "name", "value")``, ``(names, values)`` or ``{name: value}``."""
    if data is not None and is_frame(data):
        df = as_frame(data)
        if names is None:
            raise ValueError(f"{fn}(): with a DataFrame, name the label column")
        value = vals if vals is not None else numeric_columns(df, [names])[0]
        return df, to_labels(pick(df, names)), pick(df, value)
    if data is not None:
        names, vals = data, names if vals is None else vals
    if isinstance(names, dict) and vals is None:
        return None, to_labels(list(names)), list(names.values())
    if names is None:
        return None, None, None
    return None, to_labels(to_values(names)), None if vals is None else to_values(vals)


def pie(
    data: Any = None, labels: Any = None, values: Any = None, *,
    # one control
    dropdown: Any = None, dropdown_label: str = "View",
    tabs: Any = None,
    slider: Any = None, slider_label: str = "View",
    text_input: str | bool | None = None, text_placeholder: str = "Filter", text_label: str = "Filter",
    number_input: str | bool | None = None, number_min: float = 0, number_max: float = 100, number_step: float = 1,
    number_default: float = 10, number_label: str = "N", number_unit: str = "",
    # variants
    donut: bool = False, rose: bool = False, nested: bool = False, inner_labels: list | None = None, center: str = "",
    # style
    color: list[str] | None = None, inner_radius: str = "48%", outer_radius: str = "68%", border_radius: int = 6, start_angle: int = 90,
    show_labels: bool = True, label_fmt: Any = None,
    # chart
    title: str = "", legend: bool | None = None, height: Any = "420px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Pie, donut, rose and nested rings.

    ::

        pie(df, "source", "share", donut=True, center="42 TWh")
        pie(["A", "B", "C"], [40, 35, 25], rose=True)
        pie({"A": 40, "B": 60})
        pie(df, "source", tabs=["y2023", "y2024"])            # one column of values per tab
        pie(["Q1", "Q2"], [[30, 45], [18, 7]], nested=True, inner_labels=[["Sales", "Costs"]])

    For ``nested``, pass one list of values per ring, inside out. ``labels`` name the first ring and
    ``inner_labels`` holds one list of names for each further ring. JavaScript bodies read
    ``_pieData.labels`` and ``_pieData.values``. ``legend=None`` adds a legend only when the slices are not labelled.
    """
    legend = not show_labels if legend is None else legend
    label_fmt = label_fmt or js("function(p){return p.name+'\\n'+(+p.percent.toFixed(1))+'%'}")
    df, names, vals = _named("pie", data, labels, values)
    if names is None:
        raise ValueError("pie(): pass labels and values")

    def ring(nm: list[str], v: list, inner: str, outer: str, inside: bool) -> dict[str, Any]:
        v = clean(v)
        if len(nm) != len(v):
            raise ValueError(f"pie(): {len(nm)} labels but {len(v)} values")
        return {
            "type": "pie", "radius": [inner, outer], "startAngle": start_angle, "center": ["50%", "46%" if legend else "50%"],
            "data": [{"name": a, "value": b} for a, b in zip(nm, v)],
            "itemStyle": {"borderRadius": border_radius},
            "label": {"show": show_labels, "formatter": label_fmt, "overflow": "none", **({"position": "inside", "color": "#fff"} if inside else {"color": "charmi:text_dim"})},
            "labelLine": {"length": 10, "length2": 8}, "emphasis": {"scaleSize": 6},
        }

    def build(v: Any) -> dict[str, Any]:
        if v is None:
            raise ValueError("pie(): no values")
        if nested:
            rest = inner_labels or []
            if rest and not isinstance(rest[0], (list, tuple)):
                rest = [rest]  # a flat list names the second ring
            all_names = [names, *[to_labels(r) for r in rest]]
            while len(all_names) < len(v):
                all_names.append([f"Ring {len(all_names) + 1} · {i + 1}" for i in range(len(v[len(all_names)]))])
            w = 62 // len(v)
            series = [ring(all_names[i], r, f"{12 + i * w}%", f"{12 + (i + 1) * w - 2}%", i < len(v) - 1) for i, r in enumerate(v)]
        else:
            series = [ring(names, v, inner_radius if donut else "0%", outer_radius, False)]
            if rose:
                series[0]["roseType"] = "area"
        opt = drop_none({"tooltip": {"trigger": "item", "formatter": js(
            "function(p){return Charmi.esc(p.name)+'<br><b>'+Charmi.fmt(p.value)+'</b> ('+(+p.percent.toFixed(1))+'%)'}")}, "color": color, "series": series})
        if legend:
            opt.update(_legend(True, top="bottom"))
        if center:
            opt["graphic"] = {"type": "text", "left": "center", "top": "43%" if legend else "47%", "style": {
                "text": center, "fill": "charmi:text", "fontFamily": "charmi:font", "fontSize": 24, "fontWeight": 700, "textAlign": "center"}}
        return opt

    return finish(
        build, vals, resolve=lambda _, v: v if nested else pick(df, v), title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
        text_input=text_input, text_placeholder=text_placeholder, text_label=text_label,
        number_input=number_input, number_min=number_min, number_max=min(number_max, len(names)) if number_input is True else number_max,
        number_step=number_step, number_default=number_default,
        number_label=number_label, number_unit=number_unit, js_data=("_pieData", {"labels": names, "values": vals}),
    )


def funnel(
    data: Any = None, labels: Any = None, values: Any = None, *,
    dropdown: Any = None, dropdown_label: str = "Metric", tabs: Any = None, slider: Any = None, slider_label: str = "Period",
    color_palette: list[str] | None = None, sort: str = "descending", orient: str = "vertical", gap: int = 2,
    show_labels: bool = True, label_pos: str | None = None, show_conversion: bool = True,
    title: str = "", height: Any = "460px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Conversion funnel. Labels show each stage as a share of the first; hover adds the step rate.

    ::

        funnel(["Visits", "Sign-ups", "Paid"], [12000, 1800, 420])
        funnel(df, "stage", "users")
        funnel(tabs={"Mobile": (stages, mobile), "Desktop": (stages, desktop)})
    """
    df, names, vals = _named("funnel", data, labels, values)

    def resolve(_: Any, v: Any) -> tuple[list[str], list]:
        if isinstance(v, tuple) and len(v) == 2:
            return to_labels(to_values(v[0])), to_values(v[1])
        return names or [], pick(df, v)

    def build(pair: tuple[list[str] | None, list | None]) -> dict[str, Any]:
        nm, v = pair
        if not nm or v is None:
            raise ValueError("funnel(): pass stage labels and values")
        v = clean(v)
        # White labels only fit inside wide stages.
        place = label_pos or ("inside" if min(q or 0 for q in v) > 0.3 * max(q or 0 for q in v) else "right")
        first = v[0] or 1
        items = [{"name": a, "value": b, "share": f"{b / first * 100:.1f}%" if show_conversion and i else "",
                  "step": f"{b / v[i - 1] * 100:.1f}%" if i and v[i - 1] else "",
                  # Stages are ordered, so they fade within one hue instead of taking unrelated colours.
                  "itemStyle": {"color": at(color_palette, i) if color_palette else f"charmi:c0/{1 - 0.4 * i / max(1, len(v) - 1):.2f}"}} for i, (a, b) in enumerate(zip(nm, v))]
        return drop_none({
            "tooltip": {"trigger": "item", "formatter": js(
                "function(p){var d=p.data;return '<b>'+Charmi.esc(p.name)+'</b><br>'+Charmi.fmt(p.value)+(d.share?'<br>'+d.share+' of the first stage':'')"
                "+(d.step?'<br>'+d.step+' of the previous stage':'')}")},
            "series": [{
                "type": "funnel", "left": "5%", "right": "5%" if place == "inside" else 150, "top": 8, "bottom": 8, "min": 0, "max": max(v), "minSize": "6%",
                "sort": sort, "orient": orient, "gap": gap, "data": items,
                "itemStyle": {"borderWidth": 0},
                "label": {"show": show_labels, "position": place, "formatter": js(
                    "function(p){var d=p.data;return p.name+'  '+Charmi.fmt(p.value)+(d.share?'  ('+d.share+')':'')}"),
                    **({"color": "#fff", "textBorderColor": "rgba(0,0,0,.45)", "textBorderWidth": 2} if place == "inside" else {"color": "charmi:text_dim"})},
            }],
        })

    return finish(
        build, (names, vals), resolve=resolve, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
        dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label,
    )


def _tree_data(fn: str, d: Any, path: list[str] | None, value: str | None) -> list[dict]:
    """Nested dicts, ``{name: value}``, or a DataFrame with ``path`` columns."""
    if d is None:
        raise ValueError(f"{fn}(): no data")
    if is_frame(d):
        if not path or value is None:
            raise ValueError(f"{fn}(): with a DataFrame, pass path=[columns from outer to inner] and value=column")
        return nest(d, path, value)
    if isinstance(d, dict):
        if "name" in d:
            return [d]
        return [{"name": str(k), "children": _tree_data(fn, v, None, None)} if isinstance(v, dict) else {"name": str(k), "value": v} for k, v in d.items()]
    return d


def treemap(
    data: Any = None, name_col: str | None = None, value_col: str | None = None, parent_col: str | None = None, *,
    path: list[str] | None = None, value: str | None = None,
    dropdown: dict | None = None, dropdown_label: str = "View", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Period",
    color_palette: list[str] | None = None, leaf_depth: int | None = None, roam: bool = False, show_labels: bool = True, upper_label: bool = True,
    title: str = "", height: Any = "520px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Nested rectangles sized by value. Click to zoom in.

    ::

        treemap({"Solar": 40, "Wind": 35, "Hydro": 25})
        treemap({"Renewable": {"Solar": 40, "Wind": 35}, "Fossil": {"Gas": 50}})
        treemap(df, path=["continent", "country"], value="population")

    ``leaf_depth=1`` shows one level at a time and drills down on click.
    ``name_col`` / ``value_col`` / ``parent_col`` are the older spelling of a two-level ``path``.
    """
    if path is None and name_col:
        path, value = [c for c in (parent_col, name_col) if c], value_col

    def build(d: Any) -> dict[str, Any]:
        nodes = _tree_data("treemap", d, path, value)
        deep = any(n.get("children") for n in nodes)
        return {
            "tooltip": {"formatter": js("function(p){return p.treePathInfo.slice(1).map(function(q){return Charmi.esc(q.name)}).join(' › ')+'<br><b>'+Charmi.fmt(p.value)+'</b>'}")},
            "series": [drop_none({
                "type": "treemap", "data": nodes, "leafDepth": leaf_depth, "roam": roam, "color": color_palette, "name": title or "All",
                "left": 0, "right": 0, "top": 0, "bottom": 28 if deep else 0,
                "label": {"show": show_labels, "color": "#fff", "textBorderColor": "rgba(0,0,0,.4)", "textBorderWidth": 2},
                "upperLabel": {"show": upper_label and deep, "height": 24, "color": "charmi:text", "fontWeight": 600},
                "breadcrumb": {"show": deep, "bottom": 0, "itemStyle": {"color": "charmi:border", "textStyle": {"color": "charmi:text"}}},
                "levels": [{"itemStyle": {"borderWidth": 0, "gapWidth": 4, "borderColor": "charmi:surface"}, "upperLabel": {"show": False}},
                           {"itemStyle": {"borderWidth": 3, "gapWidth": 2, "borderColor": "charmi:grid"}, "colorAlpha": [0.72, 1]} if deep else
                           {"itemStyle": {"borderWidth": 0, "gapWidth": 2}},
                           {"itemStyle": {"borderWidth": 1, "gapWidth": 1, "borderColorSaturation": 0.6}, "colorAlpha": [0.6, 0.9]}],
            })],
        }

    return finish(build, data, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def sunburst(
    data: Any = None, *, path: list[str] | None = None, value: str | None = None,
    dropdown: dict | None = None, dropdown_label: str = "View", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Period",
    color_palette: list[str] | None = None, inner_radius: str = "18%", outer_radius: str = "92%", highlight_policy: str = "ancestor",
    show_labels: bool = True, label_rotate: Any = "radial", min_angle: float = 8,
    title: str = "", height: Any = "500px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Rings of nested shares. Click a sector to zoom in, the centre to go back.

    Takes the same data as :func:`treemap`::

        sunburst(df, path=["region", "product"], value="revenue")
    """
    def build(d: Any) -> dict[str, Any]:
        return drop_none({
            "color": color_palette,
            "tooltip": {"formatter": js("function(p){return p.treePathInfo.slice(1).map(function(q){return Charmi.esc(q.name)}).join(' › ')+'<br><b>'+Charmi.fmt(p.value)+'</b>'}")},
            "series": [{
                "type": "sunburst", "data": _tree_data("sunburst", d, path, value), "radius": [inner_radius, outer_radius], "sort": "desc",
                "emphasis": {"focus": highlight_policy}, "itemStyle": {"borderRadius": 4},
                "label": {"show": show_labels, "rotate": label_rotate, "minAngle": min_angle, "color": "#fff",
                          "textBorderColor": "rgba(0,0,0,.4)", "textBorderWidth": 2, "overflow": "truncate"},
            }],
        })

    return finish(build, data, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)

