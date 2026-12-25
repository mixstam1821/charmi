"""From one-liners down to raw ECharts.

    python examples/low_level.py
"""

import charmi as ch

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
sales = [820, 932, 901, 934, 1290, 1330]

# 1. High level.
simple = ch.bar(months, sales, title="High level")

# 2. High level, then merge in any ECharts setting. A dict for "series" applies to every series.
tuned = ch.bar(months, sales, title="High level, adjusted").update(
    series={"itemStyle": {"borderRadius": 20}, "barWidth": 14},
    yAxis={"splitNumber": 3},
)

# 3. A complete ECharts option. Paste one from echarts.apache.org/examples, wrapping callbacks in ch.js().
raw = ch.chart({
    "tooltip": {"trigger": "axis", "formatter": ch.js("ps => `<b>${ps[0].name}</b>: ${ps[0].value} orders`")},
    "xAxis": {"type": "category", "data": months},
    "yAxis": {"type": "value"},
    "series": [{"type": "line", "data": sales, "step": "middle", "lineStyle": {"width": 4, "shadowBlur": 12, "shadowColor": "rgba(37,125,224,.5)"}}],
}, title="Raw ECharts")

# 4. Raw options with a charmi control.
switch = ch.with_tabs({kind: {"xAxis": {"data": months}, "yAxis": {}, "series": [{"type": kind, "data": sales}]} for kind in ("bar", "line", "scatter")},
                      title="Raw options in tabs")

ch.dashboard([ch.row(simple, tuned), ch.row(raw, switch)], title="Levels of control", output="low_level.html")
print("wrote low_level.html")
