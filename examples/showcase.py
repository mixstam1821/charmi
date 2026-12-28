"""Every chart type, several ways, each with the code that made it. Writes showcase.html.

The snippets below are executed as they are and shown above their charts.

    python examples/showcase.py [output.html]
"""

import ast
import html
import sys

import charmi as ch

SETUP = '''
import numpy as np
import pandas as pd
import charmi as ch

rng = np.random.default_rng(42)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Twelve months of sales
sales = pd.DataFrame({
    "month":  MONTHS,
    "online": [320, 332, 361, 404, 460, 510, 498, 472, 520, 561, 690, 742],
    "retail": [610, 582, 598, 571, 560, 541, 502, 495, 530, 548, 602, 688],
    "export": [150, 172, 165, 198, 214, 230, 246, 221, 252, 263, 281, 304],
    "margin": [18.2, 18.9, 19.4, 20.1, 21.3, 21.0, 20.2, 19.8, 21.9, 22.4, 23.8, 24.1],
})

# Two years of daily weather in three cities (long format: one row per day and city)
days = pd.date_range("2023-01-01", "2024-12-31")
season = -np.cos(2 * np.pi * (days.dayofyear.to_numpy() - 20) / 365.25)
weather = pd.concat([
    pd.DataFrame({
        "date": days, "city": city,
        "temp": (mean + swing * season + rng.normal(0, 2, len(days))).round(1),
        "wind": rng.weibull(2, len(days)).round(3) * breeze,
        "sun":  (7.5 + 4 * season + rng.normal(0, 1.6, len(days))).clip(0, 14).round(1),
    })
    for city, mean, swing, breeze in [("Athens", 18.5, 10, 4), ("Thessaloniki", 15.5, 11, 3), ("Heraklion", 19.5, 7, 6)]
], ignore_index=True)
athens = weather[weather.city == "Athens"]
weather["month"] = weather.date.dt.strftime("%b")
by_month = weather.pivot_table(index="city", columns="month", values="temp")[MONTHS].round(1)

# Sixty wind farms
farms = pd.DataFrame({
    "farm": [f"Farm {i:02d}" for i in range(1, 61)],
    "region": np.repeat(["Coast", "Plain", "Mountain"], 20),
    "wind_speed": np.r_[rng.normal(7.4, .8, 20), rng.normal(5.6, .7, 20), rng.normal(8.6, .9, 20)].round(1),
    "turbines": rng.integers(4, 60, 60),
    "age": rng.integers(1, 22, 60),
})
farms["capacity_factor"] = (8 + 3.4 * farms.wind_speed - 0.15 * farms.age + rng.normal(0, 1.6, 60)).round(1)

# Electricity by source
energy = pd.DataFrame({
    "kind":   ["Renewable"] * 4 + ["Fossil"] * 2 + ["Other"] * 2,
    "source": ["Wind", "Solar", "Hydro", "Biomass", "Gas", "Lignite", "Oil", "Imports"],
    "y2022":  [10.9, 7.0, 3.9, 0.5, 18.4, 5.6, 4.6, 3.5],
    "y2023":  [11.2, 9.1, 4.3, 0.5, 15.6, 4.6, 4.4, 4.9],
    "y2024":  [12.4, 11.2, 3.2, 0.6, 21.0, 3.2, 4.1, 0.9],
})
'''

# (group, function, what it is for, [(title, code), ...])
SECTIONS = [
    ("Lines, bars, points", "line", "Change over time, or any ordered x.", [
        ("Several columns", '''
ch.line(
    sales,
    "month",
    ["online", "retail", "export"],
    y_formatter="€{value}k",
)
'''),
        ("Long table, real dates, zoom", '''
smooth = (
    weather.set_index("date")
    .groupby("city")
    .temp.rolling(14)
    .mean()
    .round(1)
    .reset_index()
)

ch.line(
    smooth,
    "date",
    "temp",
    by="city",
    y_formatter="{value} °C",
    zoom=True,
)
'''),
        ("Gradient area with average, peak and target", '''
ch.line(sales, "month", "online", gradient_area=True,
        mark_avg=True, mark_max=True, mark_target=650)
'''),
        ("Stacked areas, pick the series", '''
ch.line(sales, "month", ["online", "retail", "export"],
        area=True, stacked=True, multiselect=True)
'''),
        ("Tabs", '''
ch.line(
    sales, "month", tabs=["online", "retail", "margin"], area=True
)
'''),
        ("Steps and dashes", '''
ch.line(
    list(range(24)),
    {
        "Tariff": [9] * 7 + [16] * 10 + [22] * 5 + [9] * 2,
        "Market": rng.normal(14, 2, 24).round(1),
    },
    step="end",
    line_style=["solid", "dashed"],
    show_symbols=False,
    x_name="Hour",
    y_formatter="{value} ct",
)
'''),
    ]),
    ("Lines, bars, points", "bar", "Compare amounts between categories.", [
        ("Grouped", '''
ch.bar(sales.head(6), "month", ["online", "retail", "export"])
'''),
        ("Stacked", '''
ch.bar(
    sales,
    "month",
    ["online", "retail", "export"],
    stacked=True,
    y_formatter="€{value}k",
)
'''),
        ("Horizontal ranking with a top-N control", '''
ch.bar(
    farms.sort_values("capacity_factor"),
    "farm",
    "capacity_factor",
    horizontal=True,
    show_labels=True,
    number_input=True,
    number_label="Top",
    number_default=10,
)
'''),
        ("Above and below normal", '''
years = list(range(1970, 2025))
anomaly = [
    round(-0.4 + 0.028 * i + rng.normal(0, 0.22), 2)
    for i in range(55)
]

ch.bar(
    years,
    anomaly,
    color="#d1495b",
    negative_color="#2e86ab",
    border_radius=2,
    y_formatter="{value} °C",
)
'''),
        ("Waterfall", '''
ch.bar(
    ["2023", "New clients", "Upsell", "Churn", "Discounts", "2024"],
    [420, 130, 64, -58, -22, 534],
    waterfall=True,
    totals=["2023", "2024"],
    show_labels=True,
    x_rotate=25,
)
'''),
        ("Mirrored", '''
ch.bar(
    ["0-14", "15-29", "30-44", "45-59", "60-74", "75+"],
    {
        "Women": [6.6, 7.1, 8.9, 11.5, 9.9, 7.2],
        "Men": [7.0, 7.6, 9.0, 11.0, 8.8, 5.4],
    },
    diverging=True,
    y_formatter="{value}%",
)
'''),
        ("Bars with a line on a second axis", '''
ch.bar(
    sales,
    "month",
    "online",
    y2="margin",
    y2_name="Margin",
    y2_formatter="{value}%",
)
'''),
        ("Filter by typing", '''
ch.bar(
    farms,
    "farm",
    "turbines",
    text_input=True,
    text_placeholder="Try 'farm 1'",
    background=True,
    x_rotate=45,
)
'''),
    ]),
    ("Lines, bars, points", "scatter", "How two measures relate.", [
        ("Bubbles by group", '''
ch.scatter(
    farms,
    "wind_speed",
    "capacity_factor",
    by="region",
    size="turbines",
    label="farm",
)
'''),
        ("Trend line", '''
ch.scatter(farms, "wind_speed", "capacity_factor", regression=True)
'''),
        ("A trend per group", '''
ch.scatter(
    farms, "age", "capacity_factor", by="region", regression=True
)
'''),
        ("20,000 points", '''
x = rng.normal(size=20_000)
y = 0.6 * x + rng.normal(size=20_000) * 0.7

ch.scatter(x.round(3), y.round(3), symbol_size=3, opacity=0.35)
'''),
    ]),
    ("Lines, bars, points", "candlestick", "Open, high, low and close per period.", [
        ("With volume and moving averages", '''
close = 100 * np.exp(np.cumsum(rng.normal(0.0008, 0.016, 200)))
stock = pd.DataFrame(
    {
        "date": pd.bdate_range("2024-01-01", periods=200),
        "open": np.r_[100, close[:-1]],
        "close": close,
    }
)
stock["high"] = stock[["open", "close"]].max(axis=1) * (
    1 + rng.uniform(0, 0.012, 200)
)
stock["low"] = stock[["open", "close"]].min(axis=1) * (
    1 - rng.uniform(0, 0.012, 200)
)
stock["volume"] = rng.integers(200_000, 900_000, 200)

ch.candlestick(
    stock, "date", volume="volume", moving_averages=[10, 30]
)
'''),
        ("Last three months, plain", '''
ch.candlestick(stock.tail(60), "date", zoom=False)
'''),
        ("Your own colours", '''
ch.candlestick(
    stock,
    "date",
    up_color="#2e86ab",
    down_color="#f2a65a",
    zoom_start=60,
)
'''),
        ("Weekly candles from daily data", '''
weekly = (
    stock.set_index("date")
    .resample("W")
    .agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
        }
    )
    .reset_index()
)

ch.candlestick(weekly, "date", moving_averages=[4], zoom=False)
'''),
    ]),
    ("Distributions", "histogram", "The shape of one variable.", [
        ("Density curve, mean and median", '''
ch.histogram(
    weather,
    "wind",
    bins=40,
    kde=True,
    mark_mean=True,
    mark_median=True,
    x_name="Wind speed, m/s",
)
'''),
        ("Change the number of bins", '''
ch.histogram(
    athens,
    "temp",
    number_input=True,
    number_default=20,
    number_min=5,
    number_max=60,
)
'''),
        ("One tab per variable", '''
ch.histogram(weather, tabs=["temp", "wind", "sun"], bins=30, kde=True)
'''),
        ("Your own bin edges, as density", '''
ch.histogram(
    athens,
    "temp",
    bins=[0, 5, 10, 15, 20, 25, 30, 40],
    density=True,
    color="#00b894",
    x_name="°C",
)
'''),
    ]),
    ("Distributions", "boxplot", "Compare distributions side by side.", [
        ("From a long table", '''
ch.boxplot(weather, "city", "temp", y_formatter="{value} °C")
'''),
        ("Violins", '''
ch.boxplot(
    weather, "city", "wind", violin=True, y_formatter="{value} m/s"
)
'''),
        ("Twelve months", '''
ch.boxplot(
    {
        m: athens.temp[athens.date.dt.strftime("%b") == m]
        for m in MONTHS
    },
    outlier_size=4,
)
'''),
        ("A slider between years", '''
ch.boxplot(
    slider={
        str(y): {
            c: g.temp
            for c, g in weather[weather.date.dt.year == y].groupby(
                "city"
            )
        }
        for y in (2023, 2024)
    },
    violin=True,
    slider_label="Year",
)
'''),
    ]),
    ("Parts of a whole", "pie", "Shares of a total, for a few categories.", [
        ("Donut with a total", '''
ch.pie(energy, "source", "y2024", donut=True, center="56.6 TWh")
'''),
        ("Plain", '''
ch.pie({"Direct": 45, "Search": 30, "Social": 15, "Email": 10})
'''),
        ("Wind rose", '''
ch.pie(
    ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
    [18, 24, 9, 6, 11, 8, 10, 14],
    rose=True,
)
'''),
        ("Slider with a play button", '''
ch.pie(
    energy,
    "source",
    slider={"2022": "y2022", "2023": "y2023", "2024": "y2024"},
    donut=True,
    slider_label="Year",
)
'''),
    ]),
    ("Parts of a whole", "treemap", "Shares with many parts, or several levels.", [
        ("Two levels from a table", '''
ch.treemap(energy, path=["kind", "source"], value="y2024")
'''),
        ("Drill down: click a block", '''
ch.treemap(
    farms, path=["region", "farm"], value="turbines", leaf_depth=1
)
'''),
        ("From a nested dict", '''
ch.treemap(
    {
        "Home": {"Docs": 24, "Photos": 180, "Music": 60},
        "Work": {"Data": 310, "Code": 45, "Papers": 30},
        "System": 95,
    }
)
'''),
        ("Tabs", '''
ch.treemap(
    tabs={
        y[1:]: dict(zip(energy.source, energy[y]))
        for y in ("y2022", "y2023", "y2024")
    }
)
'''),
    ]),
    ("Parts of a whole", "sunburst", "Levels as rings. Click to zoom in.", [
        ("Two levels", '''
ch.sunburst(energy, path=["kind", "source"], value="y2024")
'''),
        ("Three levels", '''
size = pd.cut(
    farms.turbines,
    [0, 15, 40, 60],
    labels=["Small", "Medium", "Large"],
).astype(str)
era = np.where(farms.age > 10, "Older", "Newer")

ch.sunburst(
    farms.assign(size=size, era=era),
    path=["region", "size", "era"],
    value="turbines",
)
'''),
        ("Thin rings, own palette", '''
ch.sunburst(
    energy,
    path=["kind", "source"],
    value="y2024",
    inner_radius="45%",
    color_palette=["#264653", "#e76f51", "#e9c46a"],
)
'''),
        ("Tabs", '''
ch.sunburst(
    tabs={
        y[1:]: {
            k: dict(zip(g.source, g[y]))
            for k, g in energy.groupby("kind")
        }
        for y in ("y2022", "y2024")
    }
)
'''),
    ]),
    ("Parts of a whole", "funnel", "How many are left after each step.", [
        ("Processing steps", '''
ch.funnel(
    [
        "Granules found",
        "Downloaded",
        "Passed checks",
        "Processed",
        "Published",
    ],
    [12400, 11800, 9100, 8650, 8400],
)
'''),
        ("Tabs", '''
steps = ["Visit", "Product page", "Cart", "Checkout", "Paid"]

ch.funnel(
    steps,
    tabs={
        "Desktop": [9200, 5100, 1900, 1200, 940],
        "Mobile": [14800, 6900, 1700, 800, 510],
    },
)
'''),
        ("Own palette", '''
ch.funnel(
    ["Applied", "Screened", "Interviewed", "Offered", "Hired"],
    [320, 140, 48, 12, 9],
    color_palette=[
        "#264653",
        "#2a9d8f",
        "#e9c46a",
        "#f4a261",
        "#e76f51",
    ],
)
'''),
        ("Pyramid", '''
ch.funnel(
    ["Apex", "Upper", "Middle", "Base"],
    [10, 25, 45, 80],
    sort="ascending",
    show_conversion=False,
)
'''),
    ]),
    ("Matrices and calendars", "heatmap", "A value for every pair of categories.", [
        ("A table as it is", '''
ch.heatmap(by_month)
'''),
        ("Correlation: centred on zero by itself", '''
ch.heatmap(farms.corr(numeric_only=True), x_rotate=20)
'''),
        ("Hour by weekday, own colours", '''
hours = np.arange(24)
load = [
    [
        60
        + 25 * np.sin((h - 7) / 24 * 2 * np.pi)
        + 12 * (d < 5)
        + rng.normal(0, 3)
        for h in hours
    ]
    for d in range(7)
]

ch.heatmap(
    load,
    x=hours,
    y=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    show_labels=False,
    colors=["#fff7ec", "#fdbb84", "#d7301f", "#7f0000"],
)
'''),
        ("Slider on one shared scale", '''
weather["year"] = weather.date.dt.year.astype(str)
views = {
    y: g.pivot_table(index="city", columns="month", values="sun")[
        MONTHS
    ]
    for y, g in weather.groupby("year")
}

ch.heatmap(slider=views, slider_label="Year")
'''),
    ]),
    ("Matrices and calendars", "calendar_heatmap", "One cell per day.", [
        ("Two years from a table", '''
ch.calendar_heatmap(
    athens,
    "date",
    "temp",
    value_min=0,
    colors=["#2e86ab", "#f7f3e3", "#d1495b"],
)
'''),
        ("One year from a Series", '''
commits = pd.Series(
    rng.poisson(3, 366) * rng.integers(0, 2, 366),
    index=pd.date_range("2024-01-01", periods=366),
)

ch.calendar_heatmap(
    commits, colors=["#ebedf0", "#9be9a8", "#40c463", "#216e39"]
)
'''),
        ("Gains and losses", '''
daily = pd.Series(
    rng.normal(0, 1.1, 262).round(2),
    index=pd.bdate_range("2024-01-01", periods=262),
)

ch.calendar_heatmap(daily)
'''),
        ("Tabs", '''
ch.calendar_heatmap(
    tabs={
        c: g[g.date.dt.year == 2024][["date", "sun"]].set_index(
            "date"
        )
        for c, g in weather.groupby("city")
    }
)
'''),
    ]),
    ("Hierarchies and flows", "tree", "A hierarchy you can open and close.", [
        ("Left to right", '''
org = {
    "name": "Observatory",
    "children": [
        {
            "name": "Satellites",
            "children": [
                {"name": "Radiation"},
                {"name": "Lightning"},
                {"name": "Aerosols"},
            ],
        },
        {
            "name": "Ground",
            "children": [
                {"name": "Pyranometers"},
                {"name": "Radiosondes"},
            ],
        },
        {
            "name": "Models",
            "children": [
                {"name": "Forecast"},
                {"name": "Reanalysis"},
            ],
        },
    ],
}

ch.tree(org)
'''),
        ("Top to bottom, square corners", '''
ch.tree(org, orient="TB", edge_shape="polyline")
'''),
        ("Radial", '''
ch.tree(org, layout="radial")
'''),
        ("Closed at first: click to open", '''
ch.tree(org, initial_depth=1, symbol="emptyCircle", symbol_size=14)
'''),
    ]),
    ("Hierarchies and flows", "sankey", "Amounts moving between stages.", [
        ("Energy", '''
flows = [
    ("Gas", "Power", 21),
    ("Wind", "Power", 12.4),
    ("Solar", "Power", 11.2),
    ("Hydro", "Power", 3.2),
    ("Power", "Homes", 17),
    ("Power", "Industry", 13),
    ("Power", "Services", 14.3),
    ("Power", "Losses", 3.5),
]

ch.sankey(flows)
'''),
        ("From a table", '''
visits = pd.DataFrame(
    {
        "from": [
            "Search",
            "Search",
            "Email",
            "Social",
            "Home",
            "Home",
            "Product",
            "Product",
        ],
        "to": [
            "Home",
            "Product",
            "Product",
            "Home",
            "Product",
            "Exit",
            "Cart",
            "Exit",
        ],
        "users": [420, 260, 180, 240, 390, 270, 310, 520],
    }
)

ch.sankey(visits, "from", "to", "users")
'''),
        ("Vertical", '''
ch.sankey(flows, orient="vertical", node_gap=24)
'''),
        ("Tabs", '''
ch.sankey(
    tabs={
        "Weekday": flows,
        "Weekend": [
            (a, b, round(v * f, 1))
            for (a, b, v), f in zip(
                flows, [0.6, 1, 1.1, 1, 1.05, 0.4, 0.8, 0.9]
            )
        ],
    }
)
'''),
    ]),
    ("Hierarchies and flows", "chord", "Flows between members of one group.", [
        ("Trips between cities", '''
cities = ["Athens", "Thessaloniki", "Patras", "Heraklion", "Ioannina"]
trips = [
    [0, 52, 34, 41, 12],
    [49, 0, 9, 14, 16],
    [31, 8, 0, 3, 7],
    [38, 12, 2, 0, 1],
    [11, 15, 6, 1, 0],
]

ch.chord(trips, cities)
'''),
        ("Own palette", '''
ch.chord(
    trips,
    cities,
    color_palette=[
        "#264653",
        "#2a9d8f",
        "#e9c46a",
        "#f4a261",
        "#e76f51",
    ],
)
'''),
        ("From a square table", '''
teams = pd.DataFrame(
    rng.integers(0, 30, (7, 7)) * (1 - np.eye(7, dtype=int)),
    columns=list("ABCDEFG"),
    index=list("ABCDEFG"),
)

ch.chord(teams)
'''),
        ("Slider", '''
ch.chord(
    slider={
        s: ((np.array(trips) * f).round(1), cities)
        for s, f in {
            "Winter": 1,
            "Spring": 1.2,
            "Summer": [[1], [1], [1], [3], [1]],
        }.items()
    }
)
'''),
    ]),
    ("Hierarchies and flows", "network", "Who is connected to whom. Drag the nodes.", [
        ("Dependencies with groups", '''
deps = [
    ("satpy", "numpy"),
    ("satpy", "xarray"),
    ("satpy", "pyresample"),
    ("satpy", "dask"),
    ("xarray", "numpy"),
    ("xarray", "pandas"),
    ("xarray", "dask"),
    ("pandas", "numpy"),
    ("pyresample", "numpy"),
    ("dask", "numpy"),
    ("charmi", "pandas"),
    ("charmi", "numpy"),
]
kinds = {
    "numpy": "Arrays",
    "xarray": "Arrays",
    "dask": "Arrays",
    "pandas": "Tables",
    "charmi": "Charts",
}

ch.network(
    deps,
    groups={**kinds, "satpy": "Geo", "pyresample": "Geo"},
    directed=True,
)
'''),
        ("Circular layout", '''
ch.network(deps, layout="circular")
'''),
        ("Weighted links from a table", '''
ch.network(
    pd.DataFrame(
        {
            "a": ["Ana", "Ana", "Ben", "Eva", "Eva", "Leo"],
            "b": ["Ben", "Eva", "Eva", "Leo", "Mia", "Mia"],
            "mails": [42, 8, 15, 30, 4, 22],
        }
    ),
    "a",
    "b",
    "mails",
    size_range=(24, 50),
)
'''),
        ("120 nodes", '''
links = [
    (f"n{i}", f"n{int(rng.integers(0, i) * rng.random())}")
    for i in range(1, 120)
]

ch.network(links, show_labels=False, size_range=(4, 30))
'''),
    ]),
    ("Several measures", "radar", "Profiles across a handful of measures.", [
        ("Three models", '''
models = pd.DataFrame(
    {
        "model": ["U-Net", "LightGBM", "Persistence"],
        "POD": [0.78, 0.71, 0.55],
        "Precision": [0.62, 0.66, 0.48],
        "CSI": [0.53, 0.52, 0.35],
        "Speed": [0.45, 0.9, 1],
        "Calibration": [0.7, 0.82, 0.4],
    }
)

ch.radar(models, name="model", max_values=[1] * 5)
'''),
        ("Circular grid, no fill", '''
ch.radar(models, name="model", shape="circle", area=False)
'''),
        ("One item from a dict", '''
ch.radar(
    {"Striker": [88, 91, 62, 34, 78]},
    ["Pace", "Shooting", "Passing", "Defending", "Physical"],
    max_values=[100] * 5,
)
'''),
        ("Tabs", '''
ch.radar(
    tabs={
        r: g[["wind_speed", "turbines", "age", "capacity_factor"]]
        .mean()
        .to_frame(r)
        .T.round(1)
        for r, g in farms.groupby("region")
    },
    max_values=[10, 45, 20, 45],
)
'''),
    ]),
    ("Several measures", "parallel", "Many measures for many rows. Drag along an axis to filter.", [
        ("Coloured by group", '''
ch.parallel(
    farms,
    ["wind_speed", "turbines", "age", "capacity_factor"],
    by="region",
)
'''),
        ("A text column as an axis", '''
ch.parallel(
    farms,
    ["region", "wind_speed", "capacity_factor", "turbines"],
    by="region",
    smooth=True,
)
'''),
        ("700 days", '''
ch.parallel(
    athens, ["temp", "sun", "wind"], opacity=0.12, line_width=1
)
'''),
        ("A few products", '''
phones = pd.DataFrame(
    {
        "model": ["A", "B", "C", "D"],
        "price": [399, 649, 899, 1199],
        "battery": [21, 17, 24, 28],
        "weight": [168, 175, 201, 227],
        "score": [71, 78, 84, 90],
    }
)

ch.parallel(
    phones,
    ["price", "battery", "weight", "score"],
    by="model",
    line_width=4,
    opacity=0.8,
)
'''),
    ]),
    ("Several measures", "gauge", "One number against its range.", [
        ("Progress", '''
ch.gauge(68, unit="%")
'''),
        ("Zones and tabs", '''
zones = [
    {"max": 40, "color": "#cf222e"},
    {"max": 70, "color": "#bf8700"},
    {"max": 100, "color": "#1a7f37"},
]

ch.gauge(
    tabs={"North": 82, "Centre": 55, "South": 31},
    zones=zones,
    unit="%",
)
'''),
        ("Its own range", '''
ch.gauge(
    1013,
    min_val=960,
    max_val=1060,
    unit=" hPa",
    pointer_color="#6a4ce2",
)
'''),
        ("Slider", '''
ch.gauge(
    slider={"Q1": 12, "Q2": 34, "Q3": 71, "Q4": 96},
    unit="%",
    slider_label="Quarter",
)
'''),
    ]),
    ("3D", "surface", "A function or a grid of heights. Drag to rotate, click and scroll to zoom.", [
        ("Ripple from a function", '''
def ripple(x, y):
    r = np.hypot(x, y) + 1e-9
    return np.sin(r) / r

ch.surface(ripple, x=(-12, 12), y=(-12, 12), points=80)
'''),
        ("Terrain from a matrix, own colours", '''
gx, gy = np.meshgrid(np.linspace(-3, 3, 80), np.linspace(-3, 3, 80))
peaks = (
    3 * (1 - gx) ** 2 * np.exp(-(gx**2) - (gy + 1) ** 2)
    - 10 * (gx / 5 - gx**3 - gy**5) * np.exp(-(gx**2) - gy**2)
    - np.exp(-((gx + 1) ** 2) - gy**2) / 3
)

ch.surface(
    peaks,
    x=gx[0],
    y=gy[:, 0],
    wireframe=False,
    z_name="height",
    colors=[
        "#1d3557",
        "#457b9d",
        "#a8dadc",
        "#e9c46a",
        "#8d6e4b",
        "#ffffff",
    ],
)
'''),
        ("A moving wave: press play", '''
ch.surface(
    slider={
        f"{t:.1f} s": (
            lambda x, y, t=t: np.sin(x + 2 * t) * np.cos(y)
        )
        for t in np.arange(0, 3.2, 0.4)
    },
    x=(-4, 4),
    y=(-4, 4),
    points=45,
    slider_label="Time",
)
'''),
        ("Planck's law", '''
def planck(wavelength, temperature):
    return (
        1.191e8
        / wavelength**5
        / (np.exp(14388 / (wavelength * temperature)) - 1)
        / 1e6
    )


ch.surface(
    planck,
    x=(0.2, 3),
    y=(3000, 6000),
    x_name="µm",
    y_name="K",
    z_name="radiance",
    colors=["#03071e", "#9d0208", "#f48c06", "#ffe169"],
)
'''),
    ]),
    ("3D", "scatter3d", "Points in space.", [
        ("A colour per group", '''
ch.scatter3d(
    farms,
    "wind_speed",
    "age",
    "capacity_factor",
    by="region",
    label="farm",
)
'''),
        ("Colour scale and size", '''
ch.scatter3d(
    farms,
    "wind_speed",
    "age",
    "capacity_factor",
    color_by="turbines",
    size="turbines",
    label="farm",
)
'''),
        ("A turning galaxy", '''
r = rng.uniform(0, 4, 4000)
angle = (
    2.2 * r
    + rng.integers(0, 2, 4000) * np.pi
    + rng.normal(0, 0.25, 4000)
)

ch.scatter3d(
    (r * np.cos(angle)).round(3),
    (r * np.sin(angle)).round(3),
    rng.normal(0, 0.12, 4000).round(3) * np.exp(-r),
    color_by=r.round(2),
    symbol_size=2.5,
    box=(120, 120, 40),
    rotate=True,
)
'''),
        ("Three clusters", '''
points = np.vstack(
    [
        rng.normal(c, 0.5, (120, 3))
        for c in [(0, 0, 0), (3, 1, 2), (1, 3, 3)]
    ]
).round(2)
cloud = pd.DataFrame(points, columns=["PC1", "PC2", "PC3"]).assign(
    cluster=np.repeat(["A", "B", "C"], 120)
)

ch.scatter3d(
    cloud,
    "PC1",
    "PC2",
    "PC3",
    by="cluster",
    symbol_size=7,
    opacity=0.7,
)
'''),
    ]),
    ("3D", "bar3d", "Columns on a grid.", [
        ("Months by city", '''
ch.bar3d(by_month, z_name="°C")
'''),
        ("Hour by weekday", '''
ch.bar3d(
    load,
    x=hours,
    y=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    bevel=0,
    colors=["#fee8c8", "#fdbb84", "#e34a33", "#7f0000"],
)
'''),
        ("From a long table", '''
counts = farms.assign(
    size=pd.cut(
        farms.turbines,
        [0, 15, 30, 45, 60],
        labels=["1-15", "16-30", "31-45", "46-60"],
    ).astype(str)
)
counts = counts.groupby(
    ["region", "size"], as_index=False
).farm.count()

ch.bar3d(
    counts, "size", "region", "farm", z_name="farms", bevel=0.4
)
'''),
        ("Tabs on one shared scale", '''
ch.bar3d(
    tabs={
        y: g.pivot_table(
            index="city", columns="month", values="sun"
        )[MONTHS]
        for y, g in weather.groupby("year")
    }
)
'''),
    ]),
    ("3D", "line3d", "Paths through space.", [
        ("Lorenz attractor", '''
p = np.empty((6000, 3))
p[0] = 1, 1, 1
for i in range(1, 6000):
    x, y, z = p[i - 1]
    p[i] = p[i - 1] + 0.008 * np.array(
        [10 * (y - x), x * (28 - z) - y, x * y - 8 / 3 * z]
    )

ch.line3d(
    *p.T.round(2),
    color_by=np.arange(6000),
    line_width=2,
    rotate=True,
    colors=["#6a4ce2", "#ee7fac", "#f2a600"],
)
'''),
        ("Helix", '''
t = np.linspace(0, 8 * np.pi, 500)

ch.line3d(
    np.cos(t).round(3),
    np.sin(t).round(3),
    t.round(3),
    line_width=6,
    color="#00b894",
)
'''),
        ("Several balloon flights", '''
flights = []
for name, u, v in [
    ("00 UTC", 1.2, 0.4),
    ("06 UTC", 0.8, -0.5),
    ("12 UTC", 0.3, 0.9),
]:
    height = np.linspace(0, 30, 150)
    flights.append(
        pd.DataFrame(
            {
                "flight": name,
                "height": height,
                "east": np.cumsum(
                    u * height / 30 + rng.normal(0, 0.3, 150)
                ),
                "north": np.cumsum(
                    v * height / 30 + rng.normal(0, 0.3, 150)
                ),
            }
        )
    )

ch.line3d(
    pd.concat(flights).round(2),
    "east",
    "north",
    "height",
    by="flight",
)
'''),
        ("Trefoil knot", '''
t = np.linspace(0, 2 * np.pi, 600)

ch.line3d(
    (np.sin(t) + 2 * np.sin(2 * t)).round(3),
    (np.cos(t) - 2 * np.cos(2 * t)).round(3),
    (-np.sin(3 * t)).round(3),
    color_by=np.sin(3 * t).round(3),
    line_width=9,
    box=(100, 100, 45),
)
'''),
    ]),
    ("Beyond the functions", "chart", "Any raw ECharts option works, including types without their own function.", [
        ("Adjust a high-level chart", '''
ch.bar(sales, "month", "online").update(
    series={"itemStyle": {"borderRadius": 30}, "barWidth": 12},
    yAxis={"max": 900},
)
'''),
        ("Stream graph", '''
ch.chart(
    {
        "singleAxis": {
            "type": "value",
            "min": 0,
            "max": 11,
            "axisLabel": {"formatter": ch.js(f"i => {MONTHS}[i]")},
        },
        "tooltip": {"trigger": "axis"},
        "legend": {"top": 0},
        "series": [
            {
                "type": "themeRiver",
                "label": {"show": False},
                "data": [
                    [i, sales[c][i], c]
                    for c in ("online", "retail", "export")
                    for i in range(12)
                ],
            }
        ],
    }
)
'''),
        ("Polar bars", '''
ch.chart(
    {
        "angleAxis": {
            "max": 100,
            "startAngle": 90,
            "splitLine": {"show": False},
        },
        "polar": {"radius": ["18%", "88%"]},
        "radiusAxis": {
            "type": "category",
            "data": ["Move", "Train", "Stand", "Sleep"],
            "axisLabel": {"interval": 0},
        },
        "tooltip": {},
        "series": [
            {
                "type": "bar",
                "coordinateSystem": "polar",
                "data": [82, 64, 91, 73],
                "roundCap": True,
                "colorBy": "data",
                "barWidth": 18,
            }
        ],
    }
)
'''),
        ("A pulsing map of stations", '''
ch.chart({
    "xAxis": {"type": "value", "min": 19, "max": 29, "name": "°E"}, "yAxis": {"type": "value", "min": 34, "max": 42, "name": "°N"},
    "tooltip": {"formatter": ch.js("p => p.name")},
    "series": [{"type": "effectScatter", "symbolSize": 14, "rippleEffect": {"scale": 4}, "label": {"show": True, "position": "right", "formatter": "{b}"},
                "data": [{"name": n, "value": v} for n, v in {"Athens": [23.7, 38], "Thessaloniki": [22.9, 40.6], "Heraklion": [25.1, 35.3]}.items()]}],
})
'''),
    ]),
    ("Beyond the functions", "dashboard", "Blocks that go around the charts.", [
        ("Headline numbers with sparklines", '''
ch.kpi_row(
    [
        {
            "label": "Online",
            "value": "€5.9M",
            "delta": "+18%",
            "sub": "vs last year",
            "trend": sales.online,
        },
        {
            "label": "Returns",
            "value": "3.1%",
            "delta": "-0.4 pp",
            "good": "down",
            "trend": [3.9, 3.7, 3.5, 3.3, 3.1],
        },
    ]
)
'''),
        ("Table: sort, search, page, download", '''
ch.power_table(
    farms,
    page_size=6,
    color_cols={
        "capacity_factor": {
            "type": "gradient",
            "low": 24,
            "high": 42,
            "low_color": "#eaf3ff",
            "high_color": "#2370cd",
        }
    },
)
'''),
        ("Two charts that move together", '''
one = athens[athens.date.dt.year == 2024]

ch.row(
    ch.line(one, "date", "temp", zoom=True),
    ch.line(one, "date", "sun", zoom=True, color="#f2a600"),
    link=True,
)
'''),
        ("Text", '''
ch.text_block("""
### Markdown works too
Use **bold**, *italic*, `code`, [links](https://echarts.apache.org) and lists:

- one HTML file
- no server needed
""")
'''),
    ]),
]

CSS = """
.ec-code pre { white-space: pre-wrap; overflow-wrap: anywhere; font-size: 12.5px; padding: 11px 14px; }
/* code and chart share one card, and line up across a row */
.ec-row { grid-template-rows: auto 1fr; row-gap: 0; }
.ec-column { display: grid; grid-row: span 2; grid-template-rows: subgrid; row-gap: 0; }
.ec-column > .ec-card:first-child { border-bottom: 0; border-radius: var(--radius) var(--radius) 0 0; padding-bottom: 6px; }
.ec-column > :last-child { border-top: 0; border-radius: 0 0 var(--radius) var(--radius); }
.ec-column > .ec-row, .ec-column > .ec-kpi-row { background: var(--surface); border: 1px solid var(--border); border-top: 0; padding: 14px 16px; column-gap: 14px; }
.ec-column > .ec-kpi-row { grid-template-columns: 1fr; align-content: start; row-gap: 14px; }
.ec-column > .ec-row { grid-template-rows: 1fr; }
.ec-column > .ec-row > .ec-card { border: 0; padding: 0; }
.sc-head { margin: 26px 0 -4px; scroll-margin-top: 16px; }
.sc-head h2 { font-size: var(--fs-xl); font-family: var(--font-mono); letter-spacing: -0.02em; }
.sc-head p { color: var(--text-dim); }
.sc-nav { font-size: var(--fs-sm); }
.sc-nav b { display: block; margin: 14px 0 4px; color: var(--muted); font-weight: 600; }
.sc-nav a { display: inline-block; color: var(--text-dim); text-decoration: none; padding: 3px 10px; border-radius: 6px; font-family: var(--font-mono); }
.sc-nav a:hover { color: var(--text); background: var(--surface); }
.sc-nav a.on { color: var(--on-accent); background: var(--accent); }
@media (min-width: 1100px) {
  body { padding-left: 236px; }
  .sc-nav { position: fixed; left: 0; top: 0; bottom: 0; width: 208px; overflow-y: auto; padding: 14px 14px 28px; border-right: 1px solid var(--border); }
  .sc-nav a { display: block; }
}
@media (max-width: 820px) { .ec-row { row-gap: 18px; } .ec-column { grid-row: auto; display: block; } }
"""

NAV_JS = """
(() => {
  const links = [...document.querySelectorAll('.sc-nav a')], heads = links.map(a => document.querySelector(a.getAttribute('href')));
  const mark = () => {
    let at = 0;
    heads.forEach((h, i) => { if (h.getBoundingClientRect().top < 140) at = i; });
    links.forEach((a, i) => a.classList.toggle('on', i === at));
  };
  addEventListener('scroll', mark, { passive: true }); mark();
})();
"""


def run(code: str, ns: dict):
    """Execute a snippet and return the value of its last expression."""
    tree = ast.parse(code)
    last = tree.body.pop()
    exec(compile(tree, "<showcase>", "exec"), ns)
    return eval(compile(ast.Expression(last.value), "<showcase>", "eval"), ns)


def build() -> ch.Page:
    ns: dict = {}
    exec(SETUP, ns)
    total = sum(len(s[3]) for s in SECTIONS)
    nav, group = [], ""
    for g, name, *_ in [("Start", "data"), *SECTIONS]:
        if g != group:
            nav.append(f"<b>{g}</b>")
            group = g
        nav.append(f'<a href="#{name}">{name}</a>')

    def plain(body: str, script: str = ""):
        return ch.blocks.HTML(body, card=False, script=script)

    def head(name: str, text: str):
        return plain(f'<div class="sc-head" id="{name}"><h2>{html.escape(name)}</h2><p>{html.escape(text)}</p></div>')

    blocks = [plain(f'<nav class="sc-nav" aria-label="Chart types">{"".join(nav)}</nav>', NAV_JS),
              head("data", "The data that every example uses. All of it is synthetic."), ch.code_block(SETUP)]
    for _, name, text, examples in SECTIONS:
        blocks.append(head(name, text))
        cells = [ch.column(ch.code_block(code, title=title), run(code, ns)) for title, code in examples]
        blocks += [ch.row(*cells[i:i + 2], columns=2) for i in range(0, len(cells), 2)]
    return ch.dashboard(blocks, title="charmi showcase", theme_toggle=True, lazy=True,
                        subtitle=f"{total} interactive examples, each with the exact Python that draws it.")


if __name__ == "__main__":
    ch.set_css(CSS)
    out = sys.argv[1] if len(sys.argv) > 1 else "showcase.html"
    print("wrote", build().save(out, offline=True), "with", sum(len(s[3]) for s in SECTIONS), "examples")
