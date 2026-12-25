"""Every Python example in the README must run."""

import re
from pathlib import Path

import pytest

import charmi as ch
import charmi.server

README = Path(__file__).parents[1] / "README.md"


def test_readme_examples(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("webbrowser.open", lambda *_: True)
    monkeypatch.setattr(ch.server, "serve", lambda build, controls, **kw: ch.create_app(build, controls, **kw))
    blocks = re.findall(r"```python\n(.*?)```", README.read_text(encoding="utf-8"), re.S)
    assert len(blocks) > 8
    ns: dict = {}
    for code in blocks:
        exec(code, ns)
    assert (tmp_path / "report.html").stat().st_size > 10_000
