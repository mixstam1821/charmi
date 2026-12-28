"""Behaviour that only exists once the page runs."""

import sys
from pathlib import Path

import pandas as pd
import pytest

import charmi as ch

pytestmark = pytest.mark.browser
sys.path.insert(0, str(Path(__file__).parents[1] / "examples"))


def option(page, i=1):
    return page.evaluate(f"(() => {{ const o = Charmi.charts['ec{i}'].inst.getOption(); return {{n: o.series.length, x: o.xAxis?.[0].data, y: o.series[0].data}} }})()")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_gallery_draws_every_chart(open_page, theme):
    import gallery

    page = open_page(gallery.build())
    page.evaluate(f"Charmi.setTheme('{theme}')")
    page.wait_for_timeout(800)
    drawn = page.evaluate("Object.values(Charmi.charts).map(c => c.inst.getOption().series.length)")
    assert len(drawn) == page.locator(".ec-chart:has(canvas)").count() == page.locator(".ec-chart").count() > 20
    assert all(drawn)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_tabs_with_awkward_labels(open_page):
    page = open_page(ch.bar(["a"], tabs={"O'Brien \"x\" </script>": [1], "B": [2]}, x=[0]))
    page.get_by_role("tab", name="B", exact=True).click()
    assert option(page)["y"] == [2]


def test_two_chip_pickers_are_independent(open_page):
    fig = ch.line(["a", "b"], {"A": [1, 2], "B": [3, 4]}, multiselect=True)
    page = open_page(ch.dashboard([fig, fig]))
    page.get_by_role("button", name="Remove A").first.click()
    assert (option(page, 1)["n"], option(page, 2)["n"]) == (1, 2)
    page.locator(".ec-tagsel-add").click()
    page.locator(".ec-tagsel-opt").click()
    assert option(page, 1)["n"] == 2


def test_checkbox_keeps_colours(open_page):
    page = open_page(ch.bar(["a"], {"A": [1], "B": [2]}, checkboxes=True))
    colour = "Charmi.charts.ec1.inst.getOption().series.at(-1).itemStyle.color"
    before = page.evaluate(colour)
    page.get_by_role("checkbox", name="A").uncheck()
    assert option(page)["n"] == 1 and page.evaluate(colour) == before


def test_builtin_filter_and_top_n(open_page):
    page = open_page(ch.dashboard([
        ch.bar(["ant", "bee", "cat"], [1, 5, 3], text_input=True), ch.bar(["ant", "bee", "cat"], [1, 5, 3], number_input=True, number_default=2),
        ch.pie(["ant", "bee"], [1, 5], number_input=True, number_default=1)]))
    page.get_by_role("searchbox").fill("(A")            # would be an invalid regular expression
    page.wait_for_timeout(400)
    assert option(page, 1)["x"] == []
    page.get_by_role("searchbox").fill("A")
    page.wait_for_timeout(400)
    assert option(page, 1)["x"] == ["ant", "cat"]
    assert option(page, 2)["x"] == ["bee", "cat"]
    assert [d["name"] for d in option(page, 3)["y"]] == ["bee"]


def test_javascript_controls(open_page):
    page = open_page(ch.dashboard([
        ch.bar(["a", "b"], [1, 2], number_default=1, number_input="return {xAxis:{data:_barData.x.slice(0,n)},yAxis:{},series:[{type:'bar',data:[n]}]}"),
        ch.with_multi_dropdown([{"key": "k", "options": ["u", "v"]}], "return {..._mdBase, series:[{type:'bar',data:_mdData[sel.k]}]}",
                               {"u": [1], "v": [2]}, {"xAxis": {"data": ["a"]}, "yAxis": {}})]))
    page.get_by_role("button", name="Increase").click()
    assert option(page, 1)["y"] == [2]
    page.get_by_role("combobox").select_option("v")
    assert option(page, 2)["y"] == [2]


def test_slider_plays(open_page):
    page = open_page(ch.line(["a", "b"], slider={"1": [1, 1], "2": [2, 2], "3": [3, 3]}, x=[0, 0]))
    page.get_by_role("button", name="Play").click()
    page.wait_for_timeout(1500)
    assert option(page)["y"] != [1, 1]


def test_histogram_bins_stepper(open_page):
    page = open_page(ch.histogram(list(range(20)), number_input=True, number_default=4))
    assert option(page)["y"] == [5, 5, 5, 5]
    page.get_by_role("button", name="Increase").click()
    assert option(page)["y"] == [4, 4, 4, 4, 4]


def test_power_table(open_page):
    df = pd.DataFrame({"name": ["b", "a", "c"], "eur": [1000, 9, 200]})
    t = ch.power_table(df, editable_cols=True, fmt={"eur": "€{:,.0f}"})
    page = open_page(ch.dashboard([t, t]))
    first = page.locator("table").first
    first.get_by_role("columnheader", name="eur").click()
    assert first.locator("tbody td:first-child").all_inner_texts() == ["a", "c", "b"]
    # Editing a sorted table must change the row that was clicked.
    first.locator("tbody tr").first.locator("td").nth(1).dblclick()
    first.locator("input").fill("500")
    first.locator("input").press("Enter")
    assert first.locator("tbody td:first-child").all_inner_texts() == ["c", "a", "b"]
    assert page.locator("table").nth(1).locator("tbody td:first-child").all_inner_texts() == ["b", "a", "c"]
    page.get_by_role("searchbox").first.fill("€1,0")
    assert first.locator("tbody tr").count() == 1


def test_linked_charts_share_a_group(open_page):
    page = open_page(ch.dashboard([ch.line([1, 2]), ch.line([1, 2])], link=True))
    assert len(set(page.evaluate("Object.values(Charmi.charts).map(c => c.inst.group)"))) == 1


def test_missing_echarts_is_explained(open_page):
    html = ch.line([1, 2]).to_html().replace("cdn.jsdelivr.net", "localhost:1")
    assert "offline=True" in open_page(html).locator(".ec-error").inner_text()


def test_live_app(open_page):
    pytest.importorskip("uvicorn")

    def build(metric, n):
        if n == 5:
            raise ValueError("five")
        return ch.bar(["a", "b"], [n, n], title=f"{metric} {n}")

    server = ch.serve(build, {"metric": ["u", "v"], "n": (1, 5)}, port=8765, open_browser=False, block=False)
    try:
        page = open_page(server.url)
        assert option(page)["y"] == [1, 1]
        page.evaluate("window.kept = document.querySelector('canvas')")
        page.get_by_role("combobox").select_option("v")
        page.wait_for_selector("text=v 1")
        page.get_by_role("slider").fill("3")
        page.wait_for_selector("text=v 3")
        assert option(page)["y"] == [3, 3]
        assert page.evaluate("window.kept === document.querySelector('canvas')")   # updated in place, so it animates
        assert "metric=v" in page.url and "n=3" in page.url
        page.reload()
        page.wait_for_selector("text=v 3")
        page.get_by_role("slider").fill("5")
        page.wait_for_selector("text=ValueError: five")
        page.get_by_role("slider").fill("2")
        page.wait_for_selector("text=v 2")
        assert option(page)["y"] == [2, 2]
    finally:
        server.stop()


def test_3d_scenes_are_released_off_screen(open_page):
    fig = ch.surface(lambda x, y: x * y, points=12, tabs=None)
    page = open_page(ch.dashboard([fig] * 24))
    page.wait_for_function("Object.keys(Charmi.charts).length > 0")
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("Charmi.charts.ec24 && !Charmi.charts.ec1")
    assert page.evaluate("Object.keys(Charmi.charts).length") < 8
    page.evaluate("Charmi.toggleTheme()")
    page.wait_for_timeout(300)
    assert page.evaluate("Charmi.charts.ec24.inst.getOption().series.length") == 1


def test_lazy_pages_draw_on_scroll_and_keep_control_state(open_page):
    page = open_page(ch.dashboard([ch.bar(["a"], tabs={"A": [1], "B": [2]}, x=[0])] * 12, lazy=True))
    page.wait_for_function("Charmi.charts.ec1")
    assert not page.evaluate("!!Charmi.charts.ec12")
    page.evaluate("document.querySelectorAll('#ec12-ctl .ec-tab')[1].click()")   # before the chart exists
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("Charmi.charts.ec12")
    assert option(page, 12)["y"] == [2]


def test_wheel_scrolls_the_page_until_a_chart_is_clicked(open_page):
    page = open_page(ch.dashboard([ch.line(list(range(50)), zoom=True)] * 4))
    page.mouse.move(600, 250)
    page.mouse.wheel(0, 120)
    page.wait_for_function("scrollY > 50")
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_function("scrollY === 0")
    page.mouse.click(600, 250)
    page.mouse.wheel(0, -120)
    page.wait_for_function("Charmi.charts.ec1.inst.getOption().dataZoom[0].end < 100")
    assert page.evaluate("scrollY") == 0
