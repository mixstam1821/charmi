"""One report file: KPIs, linked charts, a table.

    python examples/quickstart.py
"""

import numpy as np
import pandas as pd

import charmi as ch

rng = np.random.default_rng(1)
days = pd.date_range("2024-01-01", periods=366)
df = pd.DataFrame({
    "date": days,
    "temperature": (18 - 9 * np.cos(2 * np.pi * np.arange(366) / 366) + rng.normal(0, 1.5, 366)).round(1),
    "radiation": (190 - 120 * np.cos(2 * np.pi * np.arange(366) / 366) + rng.normal(0, 25, 366)).clip(5).round(0),
})
monthly = df.resample("MS", on="date").mean().round(1)
monthly.insert(0, "month", monthly.index.strftime("%b"))

ch.dashboard(
    [
        ch.kpi_row([
            {"label": "Mean temperature", "value": f"{df.temperature.mean():.1f} °C", "trend": monthly.temperature},
            {"label": "Hottest day", "value": f"{df.temperature.max():.1f} °C", "sub": df.date[df.temperature.idxmax()].strftime("%d %B")},
            {"label": "Mean radiation", "value": f"{df.radiation.mean():.0f} W/m²", "trend": monthly.radiation},
        ]),
        # link=True: hovering or zooming one chart moves the other.
        ch.row(
            ch.line(df, "date", "temperature", title="Temperature", y_formatter="{value} °C", zoom=True),
            ch.line(df, "date", "radiation", title="Radiation", y_formatter="{value} W/m²", zoom=True, color="#f47230"),
            link=True,
        ),
        ch.row(
            ch.scatter(df, "radiation", "temperature", regression=True, title="Do they move together?"),
            ch.power_table(monthly, title="Monthly means", page_size=12),
        ),
    ],
    title="Station report",
    subtitle="Synthetic data, 2024",
    theme_toggle=True,
    output="station_report.html",
)
print("wrote station_report.html")
