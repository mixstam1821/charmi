"""charmi: beautiful, interactive ECharts from Python.

    import charmi as ch

    ch.line(df, "date", ["sales", "costs"], title="Sales").show()
    ch.dashboard([ch.row(fig1, fig2), df], title="Report", output="report.html")
"""

from typing import TYPE_CHECKING, Any

from ._serialize import js
from .blocks import (
    Block,
    Chart,
    Page,
    chart,
    code_block,
    col,
    column,
    dashboard,
    echarts_init,
    html_block,
    image_block,
    kpi_row,
    power_table,
    row,
    table_block,
    text_block,
)
from .charts import (
    bar,
    bar3d,
    boxplot,
    calendar_heatmap,
    candlestick,
    chord,
    funnel,
    gauge,
    heatmap,
    histogram,
    line,
    line3d,
    network,
    parallel,
    pie,
    radar,
    sankey,
    scatter,
    scatter3d,
    sunburst,
    surface,
    tree,
    treemap,
)
from .controls import (
    with_checkboxes,
    with_dropdown,
    with_multi_dropdown,
    with_multiselect_dropdown,
    with_number_input,
    with_slider,
    with_tabs,
    with_text_input,
)
from .style import (
    get_palette,
    register_theme,
    reset,
    reset_css,
    reset_palette,
    set_assets,
    set_css,
    set_font,
    set_output,
    set_palette,
    set_theme,
)

if TYPE_CHECKING:
    from .server import (
        Checkbox,
        Dropdown,
        NumberInput,
        RangeSlider,
        Server,
        Slider,
        Tabs,
        TextInput,
        create_app,
        mount,
        serve,
    )

__version__ = "0.3.0"

# Names used by code written before 0.2.
_js = js
_active_palette = get_palette

# Loaded on first use, so FastAPI is only needed for live apps.
_SERVER = ("Checkbox", "Dropdown", "NumberInput", "RangeSlider", "Server", "Slider", "Tabs", "TextInput", "create_app", "mount", "serve")

__all__ = [
    "Block", "Chart", "Page", "bar", "bar3d", "boxplot", "calendar_heatmap", "candlestick", "chart", "chord", "code_block", "col", "column", "dashboard", "echarts_init",
    "funnel", "gauge", "get_palette", "heatmap", "histogram", "html_block", "image_block", "js", "kpi_row", "line", "line3d", "network", "parallel",
    "pie", "power_table", "radar", "register_theme", "reset", "reset_css", "reset_palette", "row", "sankey", "scatter", "scatter3d", "set_assets", "set_css",
    "set_font", "set_output", "set_palette", "set_theme", "sunburst", "surface", "table_block", "text_block", "tree", "treemap", "with_checkboxes",
    "with_dropdown", "with_multi_dropdown", "with_multiselect_dropdown", "with_number_input", "with_slider", "with_tabs", "with_text_input",
    "Checkbox", "Dropdown", "NumberInput", "RangeSlider", "Server", "Slider", "Tabs", "TextInput", "create_app", "mount", "serve",
]


def __getattr__(name: str) -> Any:
    if name in _SERVER:
        from . import server

        return getattr(server, name)
    raise AttributeError(f"module 'charmi' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted({*globals(), *_SERVER})
