"""A live app in one function. Needs charmi[serve].

    python examples/apps/explorer.py
"""

import numpy as np
import pandas as pd

import charmi as ch

rng = np.random.default_rng(3)
days = pd.date_range("2010-01-01", "2024-12-31")
season = -np.cos(2 * np.pi * (days.dayofyear - 20) / 365.25)
DATA = pd.concat([
    pd.DataFrame({"date": days, "city": city, "temperature": mean + amp * season + 0.04 * (days.year - 2010) + rng.normal(0, 2.4, len(days))})
    for city, mean, amp in [("Athens", 18.5, 10), ("Thessaloniki", 15.5, 11), ("Heraklion", 19.5, 7)]
])  # 16,000 synthetic rows that never leave the server


def build(city, years_low, years_high, smoothing, show_trend):
    df = DATA[(DATA.city == city) & DATA.date.dt.year.between(years_low, years_high)].set_index("date").temperature
    smooth = df.rolling(smoothing, center=True, min_periods=1).mean().round(2)
    yearly = df.groupby(df.index.year).mean()
    summer = df[df.index.month.isin([6, 7, 8])]
    return [
        ch.kpi_row([
            {"label": "Mean", "value": f"{df.mean():.1f} °C", "trend": yearly},
            {"label": "Hottest day", "value": f"{df.max():.1f} °C", "sub": f"{df.idxmax():%d %b %Y}"},
            {"label": "Summer days above 30 °C", "value": int((summer > 30).sum())},
        ]),
        ch.line(smooth.reset_index(), "date", "temperature", title=f"{city}, {smoothing}-day mean", y_formatter="{value} °C", gradient_area=True, height=340),
        ch.row(
            ch.scatter(list(yearly.index), yearly.round(2), regression=show_trend, title="Yearly mean", height=300),
            ch.histogram(df, bins=30, kde=True, title="Distribution", height=300),
        ),
    ]


CONTROLS = [
    ch.Tabs("city", ["Athens", "Thessaloniki", "Heraklion"]),
    ch.RangeSlider("years", min=2010, max=2024),
    ch.Slider("smoothing", min=1, max=90, default=15, fmt="{v} days"),
    ch.Checkbox("show_trend", default=True),
]

if __name__ == "__main__":
    ch.serve(build, CONTROLS, title="Temperature explorer", subtitle="Synthetic data", layout="sidebar", theme_toggle=True)
