import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import charmi as ch  # noqa: E402

CONTROLS = {"metric": ["u", "v"], "top": (1, 5), "scale": (0.0, 0.5), "flag": False, "q": "", "n": 10}


def app(**kw):
    seen = []

    def build(metric, top, scale, flag, q, n):
        seen.append((metric, top, scale, flag, q, n))
        return ch.bar(["a", "b"], [top, n], title=metric)

    return TestClient(ch.create_app(build, CONTROLS, **kw)), seen


def test_first_page_is_rendered_and_self_hosted():
    c, seen = app(title="App")
    r = c.get("/")
    assert r.status_code == 200 and "Charmi.mount" in r.text and "http://" not in r.text.split("<body")[0]
    assert seen == [("u", 1, 0.0, False, "", 10)]
    assert c.get("/_charmi/echarts.min.js").status_code == 200


def test_update_types():
    c, seen = app()
    r = c.post("/_charmi/update", json={"metric": "v", "top": "3", "scale": 0.25, "flag": True, "q": "x", "n": 12})
    assert "Charmi.mount" in r.json()["script"]
    assert seen[-1] == ("v", 3, 0.25, True, "x", 12)
    assert isinstance(seen[-1][1], int)


def test_untrusted_input_is_constrained():
    c, seen = app()
    c.post("/_charmi/update", json={"metric": "__class__", "top": 999, "scale": "nan", "flag": "yes", "n": None, "extra": 1})
    assert seen[-1] == ("u", 5, 0.0, False, "", 10)
    assert c.post("/_charmi/update", content="[]").status_code == 400
    assert "<script>alert" not in c.get("/", params={"q": "<script>alert(1)</script>"}).text


def test_state_from_the_address_bar():
    c, seen = app()
    c.get("/?metric=v&top=4")
    assert seen[-1][:2] == ("v", 4)


def test_option_objects_are_passed_back():
    got = []
    c = TestClient(ch.create_app(lambda year: got.append(year) or ch.line([1, 2]), {"year": [2023, 2024]}))
    c.post("/_charmi/update", json={"year": "2024"})
    assert got == [2024]


def test_builder_errors_are_shown_not_raised():
    def bad(k):
        raise RuntimeError("<b>boom</b>")

    r = TestClient(ch.create_app(bad, {"k": ["a"]})).post("/_charmi/update", json={})
    assert r.status_code == 200 and "RuntimeError: &lt;b&gt;boom" in r.json()["html"]


def test_mount_at_a_path_next_to_other_routes():
    api = FastAPI()
    ch.mount(api, lambda: {"series": []}, path="/explore")
    ch.mount(api, lambda x: ch.line([x, 2]), [ch.Slider("x", max=3)], path="/two")
    c = TestClient(api)
    assert "/explore/_charmi/update" in c.get("/explore").text
    assert c.post("/two/_charmi/update", json={"x": 2}).status_code == 200


def test_missing_control_is_reported_early():
    with pytest.raises(ValueError, match="no control for argument"):
        ch.create_app(lambda a, b: None, {"a": [1]})
