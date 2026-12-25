"""Every chart type on one page. Writes docs/index.html.

All data here is synthetic.

    python examples/gallery.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

import charmi as ch

rng = np.random.default_rng(7)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# -- data --------------------------------------------------------------------

def stations() -> pd.DataFrame:
    """Two years of daily temperature at three stations, in long format."""
    days = pd.date_range("2023-01-01", "2024-12-31")
    season = -np.cos(2 * np.pi * (days.dayofyear - 20) / 365.25)
    frames = []
    for name, mean, amp in [("Athens", 18.5, 10), ("Thessaloniki", 15.5, 11), ("Heraklion", 19.5, 7)]:
        noise = pd.Series(rng.normal(0, 2.2, len(days))).ewm(span=5).mean().to_numpy()
        frames.append(pd.DataFrame({"date": days, "station": name, "temp": (mean + amp * season + noise).round(1)}))
    return pd.concat(frames, ignore_index=True)


temps = stations()
monthly = pd.DataFrame({
    "month": MONTHS,
    "solar": [310, 380, 560, 690, 830, 910, 950, 900, 720, 520, 350, 280],
    "wind": [820, 790, 700, 560, 430, 410, 520, 540, 500, 610, 740, 860],
    "hydro": [420, 450, 480, 460, 380, 290, 230, 210, 220, 270, 350, 410],
})
years = np.arange(1960, 2025)
anomaly = pd.DataFrame({"year": years, "anomaly": (-0.35 + 1.5 * ((years - 1960) / 64) ** 1.8 + rng.normal(0, 0.16, len(years))).round(2)})
sites = pd.DataFrame({
    "site": [f"Site {i:02d}" for i in range(1, 46)], "region": np.repeat(["Coast", "Plain", "Mountain"], 15),
    "wind_speed": np.r_[rng.normal(7.4, .8, 15), rng.normal(5.6, .7, 15), rng.normal(8.6, 1, 15)].round(1),
})
sites["capacity_factor"] = (6 + 3.6 * sites.wind_speed + rng.normal(0, 2, 45)).round(1)
sites["turbines"] = rng.integers(4, 60, 45)
mix = pd.DataFrame({
    "kind": ["Renewable"] * 4 + ["Fossil"] * 2 + ["Imports"],
    "source": ["Wind", "Solar", "Hydro", "Biomass", "Gas", "Lignite", "Net imports"],
    "y2022": [10.9, 7.0, 3.9, 0.5, 18.4, 5.6, 3.5], "y2024": [12.4, 11.2, 3.2, 0.5, 21.0, 3.2, 0.9],
})


# -- charts ------------------------------------------------------------------

def overview() -> list:
    last = temps[temps.station == "Athens"].set_index("date").temp
    return [
        ch.kpi_row([
            {"label": "Solar, best month", "value": "950 GWh", "delta": "+6%", "sub": "July", "trend": monthly.solar},
            {"label": "Wind, best month", "value": "860 GWh", "delta": "+2%", "sub": "December", "trend": monthly.wind},
            {"label": "Lignite share", "value": "6.1%", "delta": "-5.1 pp", "good": "down", "sub": "since 2022", "trend": [11.2, 9.8, 7.9, 6.1]},
            {"label": "Athens, mean", "value": f"{last.mean():.1f} °C", "sub": "2023 to 2024", "trend": last.resample("MS").mean()},
        ]),
        ch.line(temps, "date", "temp", by="station", title="Daily temperature at three stations", y_formatter="{value} °C", zoom=True, height=400),
        ch.row(
            ch.bar(monthly, "month", ["solar", "wind", "hydro"], stacked=True, title="Generation by month", y_formatter="{value} GWh"),
            ch.pie(mix, "source", tabs={"2024": "y2024", "2022": "y2022"}, donut=True, title="Electricity mix, TWh"),
            columns=[3, 2],
        ),
    ]


def comparisons() -> list:
    return [
        ch.row(
            ch.bar(anomaly, "year", "anomaly", color="#d1495b", negative_color="#2e86ab", border_radius=2, title="Temperature anomaly", y_formatter="{value} °C"),
            ch.scatter(sites, "wind_speed", "capacity_factor", by="region", size="turbines", label="site", title="Wind speed and capacity factor"),
        ),
        ch.row(
            ch.bar(sites.nlargest(20, "turbines"), "site", "turbines", horizontal=True, show_labels=True, number_input=True, number_label="Show top",
                   number_default=8, title="Turbines per site"),
            ch.line(monthly, "month", multiselect=True, title="Pick the series", y_formatter="{value} GWh"),
        ),
    ]


def changes() -> list:
    ages = ["0-14", "15-29", "30-44", "45-59", "60-74", "75+"]
    return [ch.row(
        ch.bar(["2022", "Solar", "Wind", "Hydro", "Lignite", "Gas", "2024"], [46.3, 4.2, 1.5, -0.7, -2.4, 2.6, 51.5], waterfall=True, totals=["2022", "2024"],
               show_labels=True, title="Generation, 2022 to 2024 (TWh)"),
        ch.bar(ages, {"Women": [7.0, 7.4, 9.1, 11.6, 9.6, 6.9], "Men": [7.4, 7.8, 9.2, 11.0, 8.5, 4.9]}, diverging=True, y_formatter="{value}%", title="Population by age"),
    )]


def distributions() -> list:
    return [
        ch.row(
            ch.histogram(temps[temps.station == "Athens"], "temp", bins=28, kde=True, mark_mean=True, mark_median=True, title="Athens daily temperature"),
            ch.boxplot(temps, "station", "temp", violin=True, y_formatter="{value} °C", title="Spread by station"),
        ),
    ]


def grids() -> list:
    t = temps.assign(month=temps.date.dt.month_name().str[:3], year=temps.date.dt.year)
    views = {str(y): g.pivot_table(index="station", columns="month", values="temp").reindex(columns=MONTHS) for y, g in t.groupby("year")}
    measures = pd.DataFrame(rng.normal(size=(200, 5)) @ (np.eye(5) + rng.normal(0, .55, (5, 5))), columns=["Temp", "Humidity", "Wind", "Ozone", "PM10"])
    daily = pd.Series(np.clip(rng.gamma(2, 4, 731) * (1 + .6 * np.sin(np.arange(731) / 58)), 0, None).round(), index=pd.date_range("2023-01-01", periods=731))
    return [
        ch.row(
            ch.heatmap(slider=views, slider_label="Year", title="Mean temperature, °C", height=330),
            ch.heatmap(measures.corr(), title="Correlation", height=372),
        ),
        ch.calendar_heatmap(daily, title="Daily count, two years"),
    ]


def hierarchies() -> list:
    long = mix.rename(columns={"y2024": "twh"})
    org = {"name": "Observatory", "children": [
        {"name": "Satellites", "children": [{"name": "Radiation"}, {"name": "Lightning"}, {"name": "Aerosols"}]},
        {"name": "Ground network", "children": [{"name": "Pyranometers"}, {"name": "Radiosondes"}]},
        {"name": "Models", "children": [{"name": "Forecast"}, {"name": "Reanalysis"}]},
    ]}
    return [
        ch.row(
            ch.treemap(long, path=["kind", "source"], value="twh", title="Treemap", height=400),
            ch.sunburst(long, path=["kind", "source"], value="twh", title="Sunburst", height=400),
        ),
        ch.row(
            ch.tree(org, title="Tree", height=380),
            ch.funnel(["Granules found", "Downloaded", "Passed checks", "Processed", "Published"], [12400, 11800, 9100, 8650, 8400], title="Funnel", height=380),
        ),
    ]


def flows() -> list:
    flow = [("Gas", "Power", 21), ("Wind", "Power", 12.4), ("Solar", "Power", 11.2), ("Hydro", "Power", 3.2), ("Power", "Homes", 17),
            ("Power", "Industry", 13), ("Power", "Services", 14.3), ("Power", "Losses", 3.5)]
    names = ["Athens", "Thessaloniki", "Patras", "Heraklion", "Ioannina"]
    trips = [[0, 52, 34, 41, 12], [49, 0, 9, 14, 16], [31, 8, 0, 3, 7], [38, 12, 2, 0, 1], [11, 15, 6, 1, 0]]
    links = [("satpy", "numpy"), ("satpy", "xarray"), ("satpy", "pyresample"), ("xarray", "numpy"), ("xarray", "pandas"), ("pandas", "numpy"),
             ("pyresample", "numpy"), ("dask", "numpy"), ("xarray", "dask"), ("satpy", "dask"), ("charmi", "pandas"), ("charmi", "numpy"), ("rioxarray", "xarray")]
    kinds = {"numpy": "Arrays", "xarray": "Arrays", "dask": "Arrays", "pandas": "Tables", "charmi": "Charts", "satpy": "Geo", "pyresample": "Geo", "rioxarray": "Geo"}
    return [
        ch.sankey(flow, title="Electricity flow, TWh", height=360),
        ch.row(ch.chord(trips, names, title="Trips between cities", height=430), ch.network(links, groups=kinds, directed=True, title="Package dependencies", height=430)),
    ]


def specialised() -> list:
    n = 180
    close = 100 * np.exp(np.cumsum(rng.normal(.0006, .016, n)))
    open_ = np.r_[100, close[:-1]]
    ohlc = pd.DataFrame({
        "date": pd.bdate_range("2024-01-01", periods=n), "open": open_, "close": close, "high": np.maximum(open_, close) * (1 + rng.uniform(0, .012, n)),
        "low": np.minimum(open_, close) * (1 - rng.uniform(0, .012, n)), "volume": rng.integers(2e5, 9e5, n)})
    models = pd.DataFrame({"model": ["U-Net", "LightGBM", "Persistence"], "POD": [.78, .71, .55], "Precision": [.62, .66, .48], "CSI": [.53, .52, .35],
                           "Speed": [.45, .9, 1.0], "Calibration": [.7, .82, .4]})
    zones = [{"max": 40, "color": "#cf222e"}, {"max": 70, "color": "#bf8700"}, {"max": 100, "color": "#1a7f37"}]
    return [
        ch.candlestick(ohlc, "date", volume="volume", moving_averages=[10, 30], title="Candlestick with volume"),
        ch.row(ch.radar(models, name="model", max_values=[1] * 5, title="Nowcast models", height=400),
               ch.parallel(sites, ["wind_speed", "turbines", "capacity_factor"], by="region", title="Parallel coordinates", height=400)),
        ch.row(ch.gauge(68, unit="%", title="Gauge"), ch.gauge(slider={"Q1": 38, "Q2": 55, "Q3": 74, "Q4": 81}, slider_label="", zones=zones, unit="%", title="Gauge with zones", height=276),
               ch.pie(["N", "NE", "E", "SE", "S", "SW", "W", "NW"], [18, 24, 9, 6, 11, 8, 10, 14], rose=True, legend=False, title="Rose")),
    ]


def tables_and_raw() -> list:
    wave = [[round(x, 2), round(float(np.sin(x) * np.exp(-x / 14)), 4)] for x in np.linspace(0, 30, 300)]
    return [
        ch.row(
            ch.power_table(sites, page_size=5, title="Sortable, searchable table",
                           color_cols={"capacity_factor": {"type": "gradient", "low": 20, "high": 45, "low_color": "#eaf3ff", "high_color": "#2370cd"}}),
            # The low-level way: any ECharts option works as it is.
            ch.chart({
                "xAxis": {"type": "value", "max": 30}, "yAxis": {"type": "value"}, "grid": {"left": 8, "right": 20, "top": 20, "bottom": 8, "containLabel": True},
                "visualMap": {"show": False, "dimension": 1, "min": -0.8, "max": 0.9, "inRange": {"color": "charmi:div"}},
                "series": [{"type": "line", "data": wave, "showSymbol": False, "lineStyle": {"width": 4}}],
            }, title="A raw ECharts option", height=330),
        ),
    ]


def build() -> ch.Page:
    return ch.dashboard([
        *overview(),
        "## Compare", *comparisons(), *changes(),
        "## Distributions", *distributions(),
        "## Matrices and calendars", *grids(),
        "## Hierarchies", *hierarchies(),
        "## Flows and networks", *flows(),
        "## Specialised", *specialised(),
        "## Tables and raw ECharts", *tables_and_raw(),
    ], title="charmi gallery", subtitle="Everything here is made in Python. The data is synthetic.", theme_toggle=True)


if __name__ == "__main__":
    out = Path(__file__).parents[1] / "docs" / "index.html"
    print("wrote", build().save(out))
