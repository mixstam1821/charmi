# Changelog

## 0.3.0

### Added

- 3D charts: `surface`, `scatter3d`, `bar3d` and `line3d`. Raw ECharts GL options work in `ch.chart()` too.
- `code_block`, `column`, `dashboard(lazy=True)` and `to_html(embed=True)`.
- `examples/showcase.py`: every chart type several ways, each with its code. A Streamlit example.

### Changed

- The mouse wheel scrolls the page until a chart is clicked, instead of being caught by zoomable charts.
- Funnels move their labels outside when a stage is too narrow for them.

### Fixed

- `radar` can be called with only `tabs=`, `dropdown=` or `slider=`.
- Radial trees, circular networks and large networks no longer spill over the edge; labels of vertical trees no longer overlap.

## 0.2.0

First packaged release. The three files `charmi.py`, `charmi_additions.py` and `charmi_serve.py` are now one package.

### Moving from the single-file version

| Before | Now |
|---|---|
| `from charmi_additions import heatmap` | `import charmi as ch; ch.heatmap(...)` |
| `from charmi_serve import serve, Dropdown` | `ch.serve(...)`, `ch.Dropdown(...)` |
| `ch.line(...)` displays at once | returns a chart; add `.show()`, or call `ch.set_output("show")` once |
| `_as_block=True` | not needed; still accepted |
| Comic Sans by default | system font; `ch.set_font("Comic Sans MS")` brings it back |
| `power_table` cells editable by default | pass `editable_cols=True` |
| `ch._js(...)` | `ch.js(...)`; the old name still works |

`output="show"`, `"html_string"` and file paths work as before. `bar(grouped=...)` had no effect and is gone.

### Added

- Charts are objects with `.show()`, `.save()` (HTML or PNG), `.to_html()`, `.update()`, `.tools()` and `.option`, and display themselves in notebooks.
- `radar`, `parallel`, `network` and `candlestick`.
- `by=` for long tables; DataFrame columns in every chart; Polars input.
- `text_input=True` and `number_input=True` filter and rank without JavaScript; the histogram gets a bin stepper.
- Play button on sliders, light/dark toggle, linked charts, sparklines in KPI cards, CSV download in `power_table`.
- `register_theme`, `set_assets`, `set_output`, `reset`; an `auto` theme.
- Live apps: short control syntax, `Checkbox`, sidebar layout, `refresh=`, shareable addresses, `create_app`, notebook support.
- `waterfall` takes `totals=`.

### Fixed

- `serve()` drew nothing until a control was changed, and used ECharts 5 where `chord` needs 6.
- Numeric and date x values were drawn at equal distances or in the wrong place; dates raised an error.
- Labels containing `'` or `</script>` broke the page.
- Two multi-selects or power tables on one page interfered with each other.
- Editing a cell in a sorted or filtered `power_table` changed a different row.
- `heatmap`, `sankey`, `sunburst`, `treemap`, `chord` and `funnel` could not be called with only `dropdown=`, `tabs=` or `slider=`.
- `set_palette()` was ignored by pie and by every chart in `charmi_additions`.
- `histogram` miscounted with uneven bin edges.
- `gauge` zones were misplaced when `min_val` was not 0.
- Box plots, regression lines and heatmaps rounded small values to zero.
- `mark_target` on horizontal bars, `waterfall` crossing zero, and `col_span`, which did nothing.
