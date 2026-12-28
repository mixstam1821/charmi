import math

import numpy as np
import pandas as pd
import pytest

import charmi as ch

DF = pd.DataFrame({"m": ["a", "b", "c"], "u": [1, 2, 3], "v": [3.5, 2.5, 1.5]})
LONG = pd.DataFrame({"t": [2000, 2001, 2000, 2001], "k": ["A", "A", "B", "B"], "v": [1, 2, 3, 4]})


def series(fig, i=0):
    return fig.option["series"][i]


# -- data shapes -------------------------------------------------------------

@pytest.mark.parametrize("fn", [ch.line, ch.bar])
@pytest.mark.parametrize("args, names", [
    ((DF, "m"), ["u", "v"]),
    ((DF, "m", "u"), ["u"]),
    ((DF, "m", ["v", "u"]), ["v", "u"]),
    ((DF, "m", {"Total": "u"}), ["Total"]),
    ((["a", "b"], {"X": [1, 2]}), ["X"]),
    ((["a", "b"], [1, 2]), ["Value"]),
    (([3, 1, 2],), ["Value"]),
    ((pd.Series([1, 2], index=["a", "b"], name="s"),), ["s"]),
])
def test_input_shapes(fn, args, names):
    assert [s["name"] for s in fn(*args).option["series"]] == names


def test_keywords_and_numpy():
    assert series(ch.bar(x=["a", "b"], y=np.array([1, 2])))["data"] == [1, 2]


def test_polars():
    pl = pytest.importorskip("polars")
    pytest.importorskip("pyarrow")
    assert series(ch.bar(pl.DataFrame({"a": ["x"], "b": [1]}), "a", "b"))["data"] == [1]


def test_long_format_is_aligned():
    fig = ch.line(LONG.iloc[:3], "t", "v", by="k")
    assert [s["name"] for s in fig.option["series"]] == ["A", "B"]
    x, y = series(fig, 1)["data"][1]
    assert x == 2001 and math.isnan(y)


def test_helpful_errors():
    with pytest.raises(KeyError, match="available: m, u, v"):
        ch.line(DF, "nope")
    with pytest.raises(ValueError, match="aggregate first"):
        ch.line(pd.concat([LONG, LONG]), "t", "v", by="k")
    with pytest.raises(ValueError, match="2 values but x has 3"):
        ch.bar(["a", "b", "c"], [1, 2])
    with pytest.raises(ValueError, match="one control per chart"):
        ch.line(DF, "m", tabs=["u"], slider=["v"])


# -- axes --------------------------------------------------------------------

def test_numeric_and_date_x_are_drawn_to_scale():
    fig = ch.line([2000, 2005, 2020], [1, 2, 3])
    assert fig.option["xAxis"]["type"] == "value"
    assert series(fig)["data"] == [[2000, 1], [2005, 2], [2020, 3]]
    assert ch.line(pd.date_range("2024", periods=3), [1, 2, 3]).option["xAxis"]["type"] == "time"


def test_horizontal_target_is_on_the_value_axis():
    assert "xAxis" in series(ch.bar(DF, "m", "u", horizontal=True, mark_target=2))["markLine"]["data"][0]


def test_long_lines_are_sampled():
    assert series(ch.line(list(range(5000))))["sampling"] == "lttb"


# -- distributions -----------------------------------------------------------

def test_histogram_uneven_edges():
    ages = [19, 26, 27, 36, 50, 74]
    assert series(ch.histogram(ages, bins=[18, 25, 35, 45, 55, 65, 75]))["data"] == [1, 2, 1, 1, 0, 1]


def test_histogram_density_integrates_to_one():
    edges = [0, 1, 3, 10]
    h = series(ch.histogram(np.random.default_rng(0).uniform(0, 10, 500), bins=edges, density=True))["data"]
    assert np.dot(h, np.diff(edges)) == pytest.approx(1)


def test_histogram_handles_missing_and_constant_values():
    assert sum(series(ch.histogram([1, None, float("nan"), 2], bins=2))["data"]) == 2
    ch.histogram([5, 5, 5], kde=True, mark_mean=True).to_html()


def test_histogram_bin_width():
    fig = ch.histogram([0, 1, 2, 3, 4], bin_width=2)
    assert series(fig)["data"] == [2, 2, 1]


def test_boxplot_statistics():
    fig = ch.boxplot({"a": [1, 2, 3, 4, 5, 100]})
    lo, q1, med, q3, hi = series(fig)["data"][0]
    assert (lo, med, hi) == (1, 3.5, 5)
    assert series(fig, 1)["data"] == [[0, 100.0]]
    assert series(ch.boxplot({"a": [1, 100, 2, 3]}, show_outliers=False))["data"][0][4] == 100


def test_small_values_are_not_rounded_away():
    assert series(ch.boxplot({"a": [1e-5, 2e-5, 3e-5]}))["data"][0][2] == pytest.approx(2e-5)
    assert series(ch.heatmap([[1.5e-6]]))["data"][0][2] == 1.5e-6


def test_regression():
    fit = series(ch.scatter([0, 1, 2], [1, 3, 5], regression=True), 1)
    assert fit["data"] == [[0, 1], [2, 5]]
    assert "slope 2" in fit["tooltip"]["formatter"]


# -- the rest ----------------------------------------------------------------

def test_scatter_drops_points_with_a_missing_coordinate():
    assert series(ch.scatter([1, 2, 3], [1, None, 3]))["data"] == [[1, 1], [3, 3]]


def test_heatmap_long_matches_matrix():
    long = pd.DataFrame({"x": ["a", "b", "a"], "y": ["p", "p", "q"], "v": [1, 2, 3]})
    assert series(ch.heatmap(long, "x", "y", "v"))["data"] == [[0, 0, 1], [1, 0, 2], [0, 1, 3], [1, 1, None]]


def test_heatmap_scale():
    assert ch.heatmap([[-1, 3]]).option["visualMap"]["min"] == -3
    fig = ch.heatmap(tabs={"a": [[1, 2]], "b": [[5, 9]]})
    assert {(o["visualMap"]["min"], o["visualMap"]["max"]) for o in fig.options.values()} == {(1, 9)}


def test_gauge_zones_with_an_offset_scale():
    fig = ch.gauge(150, min_val=100, max_val=200, zones=[{"max": 150, "color": "red"}, {"max": 200, "color": "green"}])
    assert series(fig)["axisLine"]["lineStyle"]["color"] == [[0.5, "red"], [1.0, "green"]]


def test_treemap_path():
    df = pd.DataFrame({"g": ["A", "A", "B"], "n": ["x", "y", "z"], "v": [1, 2, 4]})
    a, b = series(ch.treemap(df, path=["g", "n"], value="v"))["data"]
    assert (a["value"], b["value"]) == (3, 4)
    assert [c["name"] for c in a["children"]] == ["x", "y"]


def test_sankey_rejects_loops():
    with pytest.raises(ValueError, match="loop"):
        ch.sankey([("a", "b", 1), ("b", "a", 1)])


def test_calendar_covers_every_year():
    s = pd.Series(1, index=pd.date_range("2022-12-30", "2024-01-02"))
    assert [c["range"] for c in ch.calendar_heatmap(s).option["calendar"]] == ["2022", "2023", "2024"]


@pytest.mark.parametrize("make", [
    lambda: ch.boxplot(tabs={"q": {"a": [1, 2, 3]}}), lambda: ch.histogram(slider={"q": [1, 2, 3]}), lambda: ch.heatmap(dropdown={"q": [[1]]}),
    lambda: ch.treemap(tabs={"q": {"a": 1}}), lambda: ch.funnel(tabs={"q": (["a"], [1])}), lambda: ch.sankey(slider={"q": [("a", "b", 1)]}),
    lambda: ch.sunburst(tabs={"q": {"a": 1}}), lambda: ch.chord(tabs={"q": ([[0, 1], [1, 0]], ["a", "b"])}), lambda: ch.gauge(dropdown={"q": 4}),
    lambda: ch.calendar_heatmap(tabs={"q": {"2024-01-01": 1}}), lambda: ch.scatter(tabs={"q": ([1], [2])}), lambda: ch.radar(tabs={"q": {"a": [1, 2]}}, axes=["x", "y"]),
])
def test_controls_work_without_base_data(make):
    assert make().to_html()


def test_inputs_are_not_modified():
    s = {"A": {"type": "bar", "data": [1], "_base": {"xAxis": {}}}, "B": {"type": "bar", "data": [2]}}
    ch.with_multiselect_dropdown(s)
    assert "_base" in s["A"]
    links = [{"source": "a", "target": "b", "value": 1}]
    ch.sankey(links)
    assert links == [{"source": "a", "target": "b", "value": 1}]


def test_waterfall_runs_through_zero_and_ends_on_the_total():
    d = [p["value"][1:3] for p in series(ch.bar(["a", "b", "c", "Net"], [5, -8, 1, -2], waterfall=True))["data"]]
    assert d == [[0, 5], [5, -3], [-3, -2], [0, -2]]
    d = [p["value"][1:3] for p in series(ch.bar(["a", "Sub", "b"], [5, 0, 2], waterfall=True, totals=["Sub"]))["data"]]
    assert d == [[0, 5], [0, 5], [5, 7]]


def test_diverging_mirrors_the_second_series():
    fig = ch.bar(["a"], {"L": [2], "R": [3]}, diverging=True)
    assert [s["data"] for s in fig.option["series"]] == [[2], [-3]]


# -- 3D ----------------------------------------------------------------------

def test_surface_grid_order():
    fig = ch.surface([[1, 2, 3], [4, 5, 6]], x=[10, 20, 30], y=[0, 1])
    assert series(fig)["dataShape"] == [2, 3]
    assert series(fig)["data"][3] == [10, 1, 4]
    f = ch.surface(lambda x, y: x + 10 * y, x=(0, 1), y=(0, 2), points=3)
    assert series(f)["data"][5] == [1, 1, 11]
    with pytest.raises(ValueError, match="3 columns but x has 2"):
        ch.surface([[1, 2, 3]], x=[1, 2])


def test_scatter3d_shapes():
    df = pd.DataFrame({"a": [1, 2, None], "b": [1, 2, 3], "c": [1, 2, 3], "g": ["x", "y", "y"], "w": [5, 6, 7]})
    fig = ch.scatter3d(df, "a", "b", "c", by="g")
    assert [(s["name"], s["data"]) for s in fig.option["series"]] == [("x", [[1, 1, 1]]), ("y", [[2, 2, 2]])]
    assert series(ch.scatter3d(df, "a", "b", "c", color_by="w"))["data"][1] == [2, 2, 2, 6]
    assert len(series(ch.scatter3d([1, 2], [1, 2], [1, 2]))["data"]) == 2
    with pytest.raises(ValueError, match="x, y and z"):
        ch.scatter3d([1, 2], [1, 2])


def test_bar3d_matches_heatmap_input():
    long = pd.DataFrame({"x": ["a", "b"], "y": ["p", "p"], "v": [1, 2]})
    assert series(ch.bar3d(long, "x", "y", "v"))["data"] == [[0, 0, 1], [1, 0, 2]]


def test_gl_is_included_only_when_needed():
    flat, solid = ch.line([1, 2]).to_html(offline=True), ch.line3d([1, 2], [1, 2], [1, 2]).to_html(offline=True)
    assert len(solid) - len(flat) > 500_000
