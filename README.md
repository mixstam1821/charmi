# charmi

Beautiful, interactive [ECharts](https://echarts.apache.org) from Python. One line for a chart, one file for a dashboard, one function for a live app.

![A charmi dashboard](https://raw.githubusercontent.com/mixstam1821/charmi/main/docs/images/dashboard.png)

**[Showcase: every chart with its code](https://mixstam1821.github.io/charmi/showcase.html)** · [Gallery](https://mixstam1821.github.io/charmi/) · [Examples](https://github.com/mixstam1821/charmi/tree/main/examples) · [Changelog](https://github.com/mixstam1821/charmi/blob/main/CHANGELOG.md)

```bash
pip install charmi              # charts and dashboards
pip install "charmi[serve]"     # plus live apps (FastAPI)
pip install "charmi[png]"       # plus PNG export (Playwright)
```

```python
import pandas as pd
import charmi as ch

df = pd.DataFrame({
    "month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
    "sales": [820, 932, 901, 934, 1290, 1330],
    "costs": [400, 500, 450, 600, 700, 650],
})

ch.line(df, "month", ["sales", "costs"], title="Sales and costs").show()
```

In a notebook the chart appears under the cell. In a script it opens in your browser.

## What it is good for

| You want to | Use | You get |
|---|---|---|
| explore data in a notebook | `ch.line(df, ...)` | an interactive chart under the cell |
| send someone a report | `ch.dashboard([...], output="report.html")` | one HTML file that needs no server |
| let people explore big data or a model | `ch.serve(build, controls)` | a live app; the data stays on the server |
| add charts to a FastAPI site | `ch.mount(app, build, controls, path="/explore")` | a page next to your own routes |
| use it in Streamlit | `st.iframe(fig.to_html(embed=True))` | the chart in your Streamlit page |
| use something specific in ECharts | `ch.chart(option)` | any ECharts option, as it is |

## Charts

`line` `bar` `scatter` `pie` `histogram` `boxplot` `heatmap` `calendar_heatmap` `treemap` `sunburst` `tree` `sankey` `chord` `network` `funnel` `radar` `parallel` `gauge` `candlestick`

In 3D: `surface` `scatter3d` `bar3d` `line3d`

They take DataFrames (pandas or Polars), lists, dicts or arrays:

```python
ch.line(df)                                  # every numeric column against the index
ch.line(df, "month", {"Revenue": "sales"})   # choose and rename
ch.bar(["A", "B", "C"], [3, 7, 5])           # plain lists
```

For long tables, `by=` makes one series per group:

```python
long = df.melt("month", var_name="kind", value_name="eur")
ch.bar(long, "month", "eur", by="kind", stacked=True)
```

```python
import numpy as np

ch.surface(lambda x, y: np.sin(x) * np.cos(y), x=(-3, 3), y=(-3, 3))   # drag to rotate
```

Every function has examples in its docstring: `help(ch.bar)`.

## Controls without a server

Add one argument and the chart gets a control. It runs in the browser, so it still works in a saved file.

```python
ch.line(df, "month", tabs=["sales", "costs"])              # also dropdown=, slider= (with a play button)
ch.line(df, "month", multiselect=True)                     # or checkboxes=True
ch.bar(df, "month", "sales", number_input=True, number_label="Top", number_default=3)
ch.bar(df, "month", "sales", text_input=True)              # filter categories by name
```

`tabs`, `dropdown` and `slider` also take a dict, so each view can be a different dataset:

```python
ch.pie(["Wind", "Solar", "Gas"], slider={"2022": [11, 7, 18], "2023": [12, 9, 14], "2024": [12, 11, 21]})
```

## Dashboards

```python
fig = ch.bar(df, "month", "sales", title="Sales")

ch.dashboard([
    ch.kpi_row([{"label": "Revenue", "value": "€6.2k", "delta": "+12%", "trend": df.sales}]),
    ch.row(fig, ch.pie(df, "month", "costs", donut=True), columns=[2, 1]),
    "## Details",
    ch.power_table(df),                      # sort, search, page, download CSV
], title="First half", theme_toggle=True, output="report.html")
```

A dashboard accepts charts, DataFrames, Markdown strings and raw ECharts options. `link=True` on a row or dashboard makes the charts share their tooltip and zoom.

Files load ECharts from a CDN and are small. For a file that works offline, use `fig.save("report.html", offline=True)`, or `ch.set_assets("inline")` for everything (adds about 1.1 MB, and 0.6 MB more with 3D charts).

## Live apps

Write a function that returns a chart. Its arguments become controls.

```python
def build(metric, top, stacked):
    return ch.bar(df.nlargest(top, metric), "month", ["sales", "costs"], stacked=stacked)

ch.serve(build, {
    "metric": ["sales", "costs"],   # list: dropdown
    "top": (1, 6),                  # (min, max): slider
    "stacked": False,               # bool: checkbox
}, title="Sales explorer")
```

![A live charmi app](https://raw.githubusercontent.com/mixstam1821/charmi/main/docs/images/app.png)

Charts animate from one state to the next, the current choices are kept in the address bar, and an error in your function is shown on the page. For more control, pass `Dropdown`, `Tabs`, `Slider`, `RangeSlider`, `NumberInput`, `TextInput` and `Checkbox` objects. `refresh=5` reruns the function every five seconds.

To deploy, create the app at module level and run it with any ASGI server:

```python
app = ch.create_app(build, {"metric": ["sales", "costs"], "top": (1, 6), "stacked": False})
# uvicorn my_module:app --host 0.0.0.0
```

charmi has no login. Put one in front before exposing an app to the internet.

## Streamlit

A charmi chart is a self-contained page, so one line places it, 3D and controls included:

```python
import streamlit as st

st.iframe(fig.to_html(embed=True))
```

Streamlit widgets can drive the chart, because Streamlit reruns the script. Clicks inside the chart are not sent back to Python. See [the example](https://github.com/mixstam1821/charmi/blob/main/examples/apps/streamlit_app.py).

## From one line to raw ECharts

You are never locked in. `.update()` merges [ECharts settings](https://echarts.apache.org/en/option.html) into any chart, and `.option` is the plain dict:

```python
fig = ch.line(df, "month", "sales")
fig.update(series={"lineStyle": {"width": 5}}, yAxis={"max": 2000})
```

Or start from a complete option. Use `ch.js()` for callbacks:

```python
ch.chart({
    "tooltip": {"formatter": ch.js("p => p.name + ': ' + p.value")},
    "xAxis": {"data": ["a", "b", "c"]},
    "yAxis": {},
    "series": [{"type": "bar", "data": [5, 20, 36]}],
}, title="Raw option")
```

## Style

![Dark theme](https://raw.githubusercontent.com/mixstam1821/charmi/main/docs/images/compare_dark.png)

```python
ch.set_theme("dark")                                  # "light", "dark" or "auto"
ch.set_palette(["#0b6e4f", "#e07a5f", "#3d405b"])
ch.set_font("Georgia", scale=1.1)
ch.set_css(card_css="border-radius: 20px")
ch.register_theme("nord", base="dark", bg="#2e3440", surface="#3b4252")
ch.reset()                                            # back to the defaults
```

Both built-in palettes were checked for contrast and for colour-blind readers. In raw options, colours such as `"charmi:accent"`, `"charmi:c0"` (first palette colour) or `"charmi:c0/0.3"` (with opacity) follow the theme.

## Good to know

- Values passed to JavaScript arguments (`ch.js`, string `text_input` / `number_input`), `html_block` and `text_block` are inserted as they are. Do not build them from untrusted input. Titles, labels and table cells are escaped.
- Time axes show the times in your data, without converting them to the reader's time zone.
- Click a chart before using the wheel to zoom; until then the wheel scrolls the page.
- For very long pages, `ch.dashboard(..., lazy=True)` draws each chart when it scrolls into view.
- Everything drawn in a static page is inside the file. For millions of rows, use `ch.serve` and aggregate in Python.

## Development

```bash
git clone https://github.com/mixstam1821/charmi && cd charmi
pip install -e ".[dev]" && playwright install chromium
pytest                          # add -m "not browser" to skip the browser tests
ruff check .
python examples/gallery.py      # rebuilds docs/index.html
python examples/showcase.py docs/showcase.html
```

## License

MIT. Bundled: Apache ECharts ([Apache 2.0](https://github.com/mixstam1821/charmi/blob/main/src/charmi/static/echarts.LICENSE.txt)) and ECharts GL ([BSD 3-Clause](https://github.com/mixstam1821/charmi/blob/main/src/charmi/static/echarts-gl.LICENSE.txt)).
