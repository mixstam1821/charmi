import re

import pandas as pd
import pytest

import charmi as ch


def test_charts_compose_and_save(tmp_path):
    fig = ch.line([1, 2, 3], title="T")
    page = ch.dashboard([ch.row(fig, fig, columns=[2, 1]), pd.DataFrame({"a": [1]}), "## Head", "*note*", {"series": []}], title="Report")
    html = page.to_html()
    ids = re.findall(r'<div id="(ec\d+)" class="ec-chart"', html)
    assert len(ids) == len(set(ids)) == 3       # the same chart may appear twice
    assert ch.dashboard([fig], output=str(tmp_path / "sub" / "r.html")) == str(tmp_path / "sub" / "r.html")
    assert (tmp_path / "sub" / "r.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_offline_pages_load_nothing():
    html = ch.line([1, 2]).to_html(offline=True)
    assert not re.search(r'<(script|link)[^>]+(src|href)="http', html)
    assert "cdn.jsdelivr.net" in ch.line([1, 2]).to_html()


def test_output_argument(monkeypatch):
    assert ch.bar(["a"], [1], output="html_string").startswith("<!DOCTYPE")
    shown = []
    monkeypatch.setattr("webbrowser.open", shown.append)
    ch.set_output("show")
    assert ch.bar(["a"], [1]) is None and shown
    assert isinstance(ch.bar(["a"], [1], _as_block=True), ch.Chart)


def test_code_block():
    html = ch.code_block("x = \"<b>\"  # é\nfor i in f(1): pass")["html"]
    assert "&lt;b&gt;" in html and "<b>" not in html
    assert '<span class="tk-k">for</span>' in html and '<span class="tk-c"># é</span>' in html
    assert "not ( python" in ch.code_block("not ( python")["html"].replace('<span class="tk-k">not</span>', "not")


def test_text_is_escaped():
    html = ch.dashboard([ch.table_block(pd.DataFrame({"<b>": ["<i>"]}), title="<u>"), ch.kpi_row([{"label": "<s>", "value": 1}])], title="<h>").to_html()
    for tag in ("<b>", "<i>", "<u>", "<s>", "<h>"):
        assert tag not in html


def test_update_merges():
    fig = ch.bar(["a"], {"x": [1], "y": [2]}).update(series={"barWidth": 5}, yAxis={"type": "log"})
    assert [s["barWidth"] for s in fig.option["series"]] == [5, 5]
    assert fig.option["yAxis"]["type"] == "log" and fig.option["series"][0]["data"] == [1]
    fig = ch.bar(["a"], {"x": [1], "y": [2]}).update(series=[{}, {"barWidth": 3}])
    assert "barWidth" in fig.option["series"][1] and not fig.option["series"][0].get("barWidth")
    fig = ch.line(["a"], tabs={"p": [1], "q": [2]}, x=[0]).update(animation=False)
    assert all(o["animation"] is False for o in fig.options.values())


def test_palette_reaches_every_chart():
    ch.set_palette(["#123456"])
    for fig in (ch.pie(["a"], [1]), ch.treemap({"a": 1}), ch.histogram([1, 2]), ch.gauge(3)):
        assert "#123456" in fig.to_html()


def test_themes():
    ch.register_theme("nord", base="dark", bg="#2e3440")
    ch.set_theme("nord")
    assert 'data-theme="nord"' in ch.line([1, 2]).to_html()
    with pytest.raises(ValueError, match="unknown theme"):
        ch.set_theme("nope")
    with pytest.raises(ValueError, match="unknown theme token"):
        ch.register_theme("x", backgroud="#fff")


def test_kpi_direction():
    html = ch.kpi_row([{"label": "Cost", "value": 1, "delta": "-3%", "good": "down"}, {"label": "Flat", "value": 1, "delta": "0%"}])["html"]
    assert "ec-kpi-delta-pos" in html and "ec-kpi-delta-neg" not in html


def test_markdown():
    html = ch.text_block("## T\n- a\n- b\n\n1. c\n\n**x** `<y>` [z](https://e.org)")["html"]
    for part in ("<h2>T</h2>", "<ul>\n<li>a</li>", "<ol>\n<li>c</li>", "<strong>x</strong>", "<code>&lt;y&gt;</code>", 'href="https://e.org"'):
        assert part in html


def test_pre_0_2_blocks_still_work():
    fig = ch.line([1, 2], _as_block=True)
    page = ch.dashboard([{"html": "<p>old</p>", "script": "1", "col_span": 1}, fig]).to_html()
    assert "<p>old</p>" in page and "Charmi.mount" in fig["script"]


def test_wrong_block_type():
    with pytest.raises(TypeError, match="cannot place a int"):
        ch.dashboard([3])
