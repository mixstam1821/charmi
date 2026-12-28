"""Connections: sankey, chord, network, tree."""

from __future__ import annotations

from typing import Any

from .._data import as_frame, is_frame, labels, pick
from .._serialize import clean, js
from ._common import drop_none, finish, item_colors, legend


def _links(fn: str, data: Any, source: str, target: str, value: str | None) -> list[dict]:
    if data is None:
        raise ValueError(f"{fn}(): no links")
    if is_frame(data):
        df = as_frame(data)
        w = pick(df, value) if value is not None and (value != "value" or "value" in df.columns) else [1] * len(df)
        return [{"source": a, "target": b, "value": v} for a, b, v in zip(labels(pick(df, source)), labels(pick(df, target)), clean(w))]
    out = []
    for link in data:
        if isinstance(link, dict):
            out.append({"value": 1, **link})
        else:
            a, b, *v = link
            out.append({"source": str(a), "target": str(b), "value": clean(v[0]) if v else 1})
    return out


def _names(links: list[dict]) -> list[str]:
    return list(dict.fromkeys(str(x[k]) for x in links for k in ("source", "target")))


_EDGE = js(
    "function(p){var e=Charmi.esc;return p.dataType==='edge'?e(p.data.source)+' → '+e(p.data.target)+'<br><b>'+Charmi.fmt(p.data.value)+'</b>'"
    ":'<b>'+e(p.name)+'</b>'+(p.value!=null&&!isNaN(p.value)?'<br>'+Charmi.fmt(p.value):'')}"
)


def sankey(
    data: Any = None, source: str = "source", target: str = "target", value: str = "value", *,
    links: list | None = None, nodes: list | None = None,
    dropdown: dict | None = None, dropdown_label: str = "Flow", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Period",
    node_width: int = 18, node_gap: int = 12, orient: str = "horizontal", curve_type: str = "curve",
    color_palette: list[str] | None = None, show_labels: bool = True,
    title: str = "", height: Any = "480px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Flows between stages. The flows must not form a loop.

    ::

        sankey(df, "from", "to", "amount")
        sankey([("Email", "Landing", 400), ("Landing", "Trial", 250)])
        sankey([{"source": "Email", "target": "Landing", "value": 400}])
    """
    def build(d: Any) -> dict[str, Any]:
        lk = _links("sankey", d, source, target, value)
        _no_loops(lk)
        ns = [dict(n) for n in nodes] if nodes else [{"name": n} for n in _names(lk)]
        for n, c in zip(ns, item_colors([n["name"] for n in ns], color_palette).values()):
            n["itemStyle"] = {"color": c, **n.get("itemStyle", {})}
        return drop_none({
            "tooltip": {"trigger": "item", "formatter": _EDGE},
            "series": [{
                "type": "sankey", "data": ns, "links": lk, "nodeWidth": node_width, "nodeGap": node_gap, "orient": orient,
                "left": 8, "right": 120 if show_labels and orient == "horizontal" else 30 if show_labels else 8, "top": 8, "bottom": 28 if orient == "vertical" else 8,
                "lineStyle": {"color": "gradient", "opacity": 0.35, "curveness": 0.5 if curve_type == "curve" else 0},
                "itemStyle": {"borderWidth": 0, "borderRadius": 2},
                "label": {"show": show_labels, "position": "right" if orient == "horizontal" else "bottom"},
                "emphasis": {"focus": "adjacency"},
            }],
        })

    return finish(build, data if data is not None else links, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def _no_loops(links: list[dict]) -> None:
    """ECharts fails with an obscure message on cyclic sankeys, so check here."""
    out: dict[str, set[str]] = {}
    indeg: dict[str, int] = dict.fromkeys(_names(links), 0)
    for x in links:
        a, b = str(x["source"]), str(x["target"])
        if b not in out.setdefault(a, set()):
            out[a].add(b)
            indeg[b] += 1
    ready = [n for n, d in indeg.items() if d == 0]
    seen = 0
    while ready:
        n = ready.pop()
        seen += 1
        for m in out.get(n, ()):
            indeg[m] -= 1
            if indeg[m] == 0:
                ready.append(m)
    if seen < len(indeg):
        loop = ", ".join(n for n, d in indeg.items() if d > 0)
        raise ValueError(f"sankey(): the flows form a loop involving {loop}; use network() or chord() for cyclic data")


def chord(
    matrix: Any = None, names: list | None = None, *,
    dropdown: dict | None = None, dropdown_label: str = "Dataset", tabs: dict | None = None, slider: dict | None = None, slider_label: str = "Period",
    color_palette: list[str] | None = None,
    title: str = "", height: Any = "520px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Flows between members of one group, as a circle.

    ``matrix[i][j]`` is the flow from ``names[i]`` to ``names[j]``; a square DataFrame brings its own names::

        chord([[0, 12, 6], [8, 0, 20], [4, 15, 0]], ["Email", "Social", "Direct"])
        chord(tabs={"2023": (m23, names), "2024": (m24, names)})
    """
    def build(pair: Any) -> dict[str, Any]:
        mat, nm = pair if isinstance(pair, tuple) else (pair, names)
        if mat is None:
            raise ValueError("chord(): no matrix")
        if is_frame(mat):
            df = as_frame(mat)
            nm, mat = nm or labels(list(df.columns)), df.to_numpy().tolist()
        mat = clean(mat)
        nm = [str(n) for n in nm] if nm is not None else [str(i + 1) for i in range(len(mat))]
        if len(mat) != len(nm) or any(len(r) != len(nm) for r in mat):
            raise ValueError(f"chord(): the matrix must be square with one name per row; got {len(mat)} rows and {len(nm)} names")
        lk = [{"source": nm[i], "target": nm[j], "value": v} for i, r in enumerate(mat) for j, v in enumerate(r) if v]
        return drop_none({
            "color": color_palette, "tooltip": {"trigger": "item", "formatter": _EDGE},
            "series": [{"type": "chord", "data": [{"name": n} for n in nm], "links": lk, "emphasis": {"focus": "adjacency"},
                        "radius": ["68%", "74%"], "padAngle": 3, "itemStyle": {"borderRadius": 4}, "label": {"show": True, "fontSize": 12},
                        "lineStyle": {"color": "source", "opacity": 0.4}}],
        })

    return finish(build, matrix, title=title, height=height, col_span=col_span, output=output, as_block=_as_block,
                  dropdown=dropdown, dropdown_label=dropdown_label, tabs=tabs, slider=slider, slider_label=slider_label)


def network(
    data: Any = None, source: str = "source", target: str = "target", value: str | None = "value", *,
    groups: dict[str, str] | None = None, sizes: dict[str, float] | None = None, size_range: tuple[float, float] = (12, 46),
    layout: str = "force", repulsion: float | None = None, directed: bool = False, show_labels: bool = True,
    title: str = "", height: Any = "520px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Network graph. Drag nodes, click and scroll to zoom, hover to highlight neighbours.

    ::

        network(df, "from", "to", "weight", groups={"Ana": "Research", "Ben": "Sales"})
        network([("Ana", "Ben"), ("Ben", "Eve")], layout="circular")

    ``repulsion`` spreads the nodes; by default it shrinks as their number grows. Node size follows the number of connections unless ``sizes`` is given.
    """
    lk = _links("network", data, source, target, value)
    nm = _names(lk)
    if sizes is None:
        size = {n: float(sum(str(x["source"]) == n or str(x["target"]) == n for x in lk)) for n in nm}
    else:
        size = {n: float(sizes.get(n, 0)) for n in nm}
    lo, rng = min(size.values(), default=0), (max(size.values(), default=1) - min(size.values(), default=0)) or 1
    a, b = size_range
    cats = list(dict.fromkeys(groups.get(n, "Other") for n in nm)) if groups else []
    w = [x["value"] or 0 for x in lk]
    wr = (max(w, default=1) - min(w, default=0)) or 1
    tight = min(1.0, (16 / max(1, len(nm))) ** 0.75)  # keep large networks inside the frame
    pad = 74 if layout == "circular" and show_labels else 10
    opt = {
        "tooltip": {"formatter": _EDGE}, **legend(bool(cats), data=cats),
        "series": [drop_none({
            "type": "graph", "layout": layout, "roam": True, "draggable": layout == "force", "top": pad + (32 if cats else 0), "bottom": pad, "left": pad, "right": pad,
            "data": [drop_none({"name": n, "value": size[n], "symbolSize": a + (b - a) * ((size[n] - lo) / rng) ** 0.5,
                                "category": cats.index(groups.get(n, "Other")) if groups else None}) for n in nm],
            "links": [{**x, "source": str(x["source"]), "target": str(x["target"]), "lineStyle": {"width": 1 + 4 * ((x["value"] or 0) - min(w)) / wr if len(set(w)) > 1 else 1.5}} for x in lk],
            "categories": [{"name": c} for c in cats] or None, "force": {"repulsion": repulsion or 420 * tight, "edgeLength": [70 * tight, 170 * tight], "gravity": 0.09 / tight},
            "circular": {"rotateLabel": True}, "edgeSymbol": ["none", "arrow"] if directed else None, "edgeSymbolSize": 8 if directed else None,
            "label": {"show": show_labels, "position": "right"}, "labelLayout": {"hideOverlap": True},
            "lineStyle": {"opacity": 0.45, "curveness": 0.15 if directed or layout == "circular" else 0},
            "itemStyle": {"borderColor": "charmi:surface", "borderWidth": 2}, "emphasis": {"focus": "adjacency"},
        })],
    }
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)


def tree(
    data: dict, *, orient: str = "LR", layout: str = "orthogonal", initial_depth: int = 2, edge_shape: str = "curve",
    node_color: str = "charmi:c0", leaf_color: str = "charmi:c2", symbol: str = "circle", symbol_size: float = 10,
    title: str = "", height: Any = "560px", col_span: int = 1, output: str | None = None, _as_block: bool = False,
) -> Any:
    """Collapsible hierarchy. Click a node to open or close it.

    ::

        tree({"name": "Company", "children": [{"name": "Engineering", "children": [{"name": "Backend"}]}, {"name": "Sales"}]})

    ``orient`` is ``"LR"``, ``"RL"``, ``"TB"`` or ``"BT"``; ``layout="radial"`` draws it as a circle.
    """
    side = {"LR": ("left", "right"), "RL": ("right", "left"), "TB": ("top", "bottom"), "BT": ("bottom", "top")}[orient]
    radial = layout == "radial"

    def lab(pos: str) -> dict[str, Any]:
        return {} if radial else {"position": pos, "verticalAlign": "middle", "align": {"left": "right", "right": "left"}.get(pos, "center"), "distance": 8,
                                   "backgroundColor": "charmi:surface", "padding": [2, 3]}

    pad = {"left": 90, "right": 130} if orient in ("LR", "RL") and not radial else {"left": 24, "right": 24}
    if orient == "RL":
        pad = {"left": 130, "right": 90}
    leaf = {"position": side[1], "rotate": -90 if orient == "TB" else 90, "align": "left", "verticalAlign": "middle", "distance": 8} if orient in ("TB", "BT") and not radial else lab(side[1])
    end = 110 if orient in ("TB", "BT") else 30
    edge = {"top": 84, "bottom": 84} if radial else {"top": end if orient == "BT" else 30, "bottom": end if orient == "TB" else 30}
    if radial:
        pad = {"left": 84, "right": 84}
    opt = {
        "tooltip": {"trigger": "item", "formatter": js("function(p){return '<b>'+Charmi.esc(p.name)+'</b>'+(p.value!=null?'<br>'+Charmi.fmt(p.value):'')}")},
        "series": [drop_none({
            "type": "tree", "data": [data], **pad, **edge, "orient": None if radial else orient, "layout": layout,
            "initialTreeDepth": initial_depth, "edgeShape": None if radial else edge_shape, "symbol": symbol, "symbolSize": symbol_size, "roam": True,
            "label": lab(side[0]), "leaves": {"label": leaf, "itemStyle": {"color": leaf_color, "borderColor": leaf_color}},
            "itemStyle": {"color": node_color, "borderColor": node_color}, "lineStyle": {"width": 1.5},
            "emphasis": {"focus": "descendant"}, "expandAndCollapse": True, "animationDuration": 500,
        })],
    }
    return finish(lambda _: opt, None, title=title, height=height, col_span=col_span, output=output, as_block=_as_block)
