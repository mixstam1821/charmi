"""Live apps: controls in the browser, your Python function on the server.

Needs ``pip install "charmi[serve]"``. ::

    import charmi as ch

    def build(metric, top_n):
        return ch.bar(load(metric).head(top_n), "product", metric)

    ch.serve(build, {"metric": ["revenue", "units"], "top_n": (3, 20)}, title="Sales")
"""

from __future__ import annotations

import inspect
import logging
import socket
import threading
import time
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from . import page as _page
from ._serialize import clean, dumps
from .blocks import HTML, Block, as_block

if TYPE_CHECKING:
    from fastapi import FastAPI

log = logging.getLogger("charmi")


# -- controls ----------------------------------------------------------------

@dataclass
class Control:
    """Base class: ``name`` is the argument passed to your function."""

    name: str

    kind = ""

    def _spec(self, value: Any) -> dict[str, Any]:
        spec = {k: v for k, v in self.__dict__.items() if k not in ("default", "default_low", "default_high")}
        spec["label"] = spec.get("label") or self.name.replace("_", " ").capitalize()
        return {**spec, "kind": self.kind, "value": value}

    def _initial(self) -> dict[str, Any]:
        return {self.name: self.default}  # type: ignore[attr-defined]

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        """Read this control from untrusted input; anything invalid becomes the default."""
        raise NotImplementedError


def _number(raw: Any, lo: float, hi: float, whole: bool, default: float) -> float:
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return default
    if v != v:
        return default
    v = min(hi, max(lo, v))
    return int(round(v)) if whole else v


def _whole(*v: Any) -> bool:
    return all(float(x).is_integer() for x in v if x is not None)


@dataclass
class Dropdown(Control):
    options: Sequence[Any]
    label: str = ""
    default: Any = None
    kind = "select"

    def __post_init__(self) -> None:
        self.options = list(self.options)
        if not self.options:
            raise ValueError(f"control {self.name!r} has no options")
        if self.default is None:
            self.default = self.options[0]
        if self.default not in self.options:
            raise ValueError(f"control {self.name!r}: default {self.default!r} is not one of the options")

    def _spec(self, value: Any) -> dict[str, Any]:
        return {**super()._spec(str(value)), "options": [str(o) for o in self.options]}

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        # The browser sends text; hand the function the original object.
        return {self.name: next((o for o in self.options if str(o) == str(raw.get(self.name))), self.default)}


@dataclass
class Tabs(Dropdown):
    kind = "tabs"


@dataclass
class Slider(Control):
    """Gives whole numbers when min, max, step and default are whole."""

    min: float = 0
    max: float = 100
    step: float = 1
    default: float | None = None
    label: str = ""
    fmt: str = "{v}"
    kind = "slider"

    def __post_init__(self) -> None:
        if self.default is None:
            self.default = self.min

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        whole = _whole(self.min, self.max, self.step, self.default)
        return {self.name: _number(raw.get(self.name), self.min, self.max, whole, self.default)}  # type: ignore[arg-type]


@dataclass
class NumberInput(Control):
    min: float = 0
    max: float = 1000
    step: float = 1
    default: float = 10
    label: str = ""
    unit: str = ""
    kind = "number"
    _parse = Slider._parse


@dataclass
class RangeSlider(Control):
    """Gives your function two arguments, ``<name>_low`` and ``<name>_high``."""

    min: float = 0
    max: float = 100
    step: float = 1
    default_low: float | None = None
    default_high: float | None = None
    label: str = ""
    kind = "range"

    def _initial(self) -> dict[str, Any]:
        return {f"{self.name}_low": self.min if self.default_low is None else self.default_low,
                f"{self.name}_high": self.max if self.default_high is None else self.default_high}

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        whole = _whole(self.min, self.max, self.step, self.default_low, self.default_high)
        d = self._initial()
        lo, hi = sorted(_number(raw.get(k), self.min, self.max, whole, v) for k, v in d.items())
        return {f"{self.name}_low": lo, f"{self.name}_high": hi}


@dataclass
class TextInput(Control):
    label: str = ""
    placeholder: str = "Search"
    default: str = ""
    kind = "text"

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        return {self.name: str(raw.get(self.name, self.default))[:1000]}


@dataclass
class Checkbox(Control):
    label: str = ""
    default: bool = False
    kind = "checkbox"

    def _parse(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        v = raw.get(self.name, self.default)
        return {self.name: v if isinstance(v, bool) else str(v).lower() in ("true", "1", "on")}


Controls = Sequence[Control] | Mapping[str, Any] | None


def make_controls(controls: Controls) -> list[Control]:
    """Expand the short form: ``{"metric": [...], "year": (2000, 2024), "log": False, "name": "", "n": 10}``."""
    if controls is None:
        return []
    if not isinstance(controls, Mapping):
        return list(controls)
    out: list[Control] = []
    for name, v in controls.items():
        if isinstance(v, Control):
            out.append(v)
        elif isinstance(v, bool):
            out.append(Checkbox(name, default=v))
        elif isinstance(v, str):
            out.append(TextInput(name, default=v))
        elif isinstance(v, tuple) and len(v) in (2, 3) and all(isinstance(x, (int, float)) for x in v):
            step = v[2] if len(v) == 3 else 1 if _whole(*v) else (v[1] - v[0]) / 100
            out.append(Slider(name, min=v[0], max=v[1], step=step))
        elif isinstance(v, (int, float)):
            out.append(NumberInput(name, default=v, min=min(0, v), max=max(100, 10 * v)))
        elif isinstance(v, Sequence):
            out.append(Dropdown(name, v))
        else:
            raise TypeError(f"control {name!r}: use a list (dropdown), (min, max) (slider), bool, str or number, or a control object; got {v!r}")
    return out


# -- app ---------------------------------------------------------------------

def _call(builder: Callable[..., Any], state: dict[str, Any]) -> list[Block]:
    params = inspect.signature(builder).parameters.values()
    if any(p.kind is p.VAR_KEYWORD for p in params):
        args = state
    else:
        args = {p.name: state[p.name] for p in params if p.name in state}
    result = builder(**args)
    if inspect.isawaitable(result):
        raise TypeError("the builder must be a normal function, not async; it already runs in its own thread")
    if result is None:
        raise TypeError("the builder returned None; return a chart, a list of blocks, or a dashboard")
    return [as_block(b) for b in (result if isinstance(result, (list, tuple)) else [result])]


def _render(builder: Callable[..., Any], state: dict[str, Any]) -> tuple[str, str]:
    try:
        return _page.fragment(_call(builder, state))
    except Exception as e:  # shown on the page, so one bad input does not break the app
        log.exception("charmi: the builder failed for %s", state)
        return _page.fragment([HTML(f'<div class="ec-error">{_escape(type(e).__name__)}: {_escape(str(e))}</div>', title="Something went wrong")])


def _escape(s: str) -> str:
    import html
    return html.escape(s)


def mount(app: FastAPI, builder: Callable[..., Any], controls: Controls = None, *, title: str = "", subtitle: str = "", path: str = "/",
          layout: str = "top", refresh: float | None = None, theme: str | None = None, theme_toggle: bool = False) -> None:
    """Add a charmi app to an existing FastAPI app at ``path``. Arguments as in :func:`serve`."""
    from fastapi import Request
    from fastapi.concurrency import run_in_threadpool
    from fastapi.responses import HTMLResponse, JSONResponse, Response

    if layout not in ("top", "sidebar"):
        raise ValueError("layout must be 'top' or 'sidebar'")
    items = make_controls(controls)
    _check_names(builder, items)
    base = "/" + path.strip("/")
    api = base.rstrip("/") + "/_charmi"

    def read(raw: Mapping[str, Any]) -> dict[str, Any]:
        return {k: v for c in items for k, v in c._parse(raw).items()}

    def spec(c: Control, state: dict[str, Any]) -> dict[str, Any]:
        keys = list(c._initial())
        return c._spec(state[keys[0]] if len(keys) == 1 else [state[k] for k in keys])

    async def home(request: Request) -> Response:
        root = request.scope.get("root_path", "").rstrip("/")
        defaults = {k: v for c in items for k, v in c._initial().items()}
        state = read({**defaults, **request.query_params})
        html, script = await run_in_threadpool(_render, builder, state)
        cfg = {"url": f"{root}{api}/update", "controls": [clean(spec(c, state)) for c in items], "refresh": refresh}
        body = (f'<div class="cs-progress"></div><div class="{"cs-sidebar" if layout == "sidebar" and items else "ec-dashboard"}">'
                f'<div id="cs-controls" class="cs-bar"></div><div id="cs-chart-area" class="ec-dashboard">{html}</div></div>')
        page = _page.render(body, f"{script}\nCharmi.app({dumps(cfg)});", title=title, subtitle=subtitle, theme=theme,
                            theme_toggle=theme_toggle, offline=False, echarts_src=f"{root}{api}/echarts.min.js",
                            gl_src=f"{root}{api}/echarts-gl.min.js")
        return HTMLResponse(page)

    async def update(request: Request) -> Response:
        try:
            raw = await request.json()
        except ValueError:
            raw = None
        if not isinstance(raw, dict):
            return JSONResponse({"detail": "expected a JSON object"}, status_code=400)
        html, script = await run_in_threadpool(_render, builder, read(raw))
        return JSONResponse({"html": html, "script": script})

    def script(name: str) -> Callable[[], Any]:
        async def send() -> Response:
            return Response(_page.asset(name), media_type="text/javascript", headers={"Cache-Control": "public, max-age=604800"})
        send.__annotations__ = {}
        return send

    for fn in (home, update):  # resolve the annotations FastAPI reads; Request is only imported here
        fn.__annotations__ = {"request": Request}
    app.add_api_route(base, home, methods=["GET"], include_in_schema=False)
    app.add_api_route(f"{api}/update", update, methods=["POST"], include_in_schema=False)
    for name in ("echarts.min.js", "echarts-gl.min.js"):
        app.add_api_route(f"{api}/{name}", script(name), methods=["GET"], include_in_schema=False)


def _check_names(builder: Callable[..., Any], items: list[Control]) -> None:
    given = {k for c in items for k in c._initial()}
    params = inspect.signature(builder).parameters.values()
    missing = [p.name for p in params if p.default is p.empty and p.kind not in (p.VAR_KEYWORD, p.VAR_POSITIONAL) and p.name not in given]
    if missing:
        raise ValueError(f"no control for argument(s) {', '.join(missing)}; controls provide: {', '.join(sorted(given)) or 'nothing'}")


def create_app(builder: Callable[..., Any], controls: Controls = None, **kwargs: Any) -> FastAPI:
    """The app without running it, for deployment: ``uvicorn my_module:app``."""
    try:
        from fastapi import FastAPI
    except ImportError:
        raise ImportError("live apps need FastAPI and uvicorn: pip install 'charmi[serve]'") from None
    app = FastAPI(title=kwargs.get("title") or "charmi app", docs_url=None, redoc_url=None, openapi_url=None)
    mount(app, builder, controls, **kwargs)
    return app


class Server:
    """A running app. Call :meth:`stop` to end it."""

    def __init__(self, app: FastAPI, host: str, port: int) -> None:
        import uvicorn

        self.url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
        self._server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def _start(self) -> Server:
        self._thread.start()
        deadline = time.time() + 10
        while not self._server.started:
            if not self._thread.is_alive() or time.time() > deadline:
                raise RuntimeError(f"could not start the server at {self.url}")
            time.sleep(0.02)
        return self

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=5)

    def _repr_html_(self) -> str:
        return f'<iframe src="{self.url}" style="width:100%;height:640px;border:0"></iframe>'

    def __repr__(self) -> str:
        return f"<charmi.Server {self.url}>"


def _free_port(host: str, start: int) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    raise OSError(f"no free port between {start} and {start + 49}")


def serve(builder: Callable[..., Any], controls: Controls = None, *, title: str = "", subtitle: str = "", layout: str = "top",
          refresh: float | None = None, theme: str | None = None, theme_toggle: bool = False,
          host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True, block: bool | None = None) -> Server | None:
    """Run a function as a live app.

    Every time a control changes, ``builder`` runs again on the server and the page animates to the
    new result. Data stays on the server; only what is drawn is sent.

    Parameters
    ----------
    builder : gets one argument per control, by name. Returns a chart, a list of blocks, a dashboard,
        or a raw ECharts option.
    controls : a list of control objects, or the short form::

            {"metric": ["revenue", "units"],   # dropdown
             "year": (2000, 2024),             # slider; add a third number for the step
             "log_scale": False,               # checkbox
             "search": "",                     # text box
             "n": 10}                          # number

    layout : ``"top"`` or ``"sidebar"``.
    refresh : rerun every this many seconds, for live data.
    port : the first port to try; the next free one is used if it is taken.
    block : wait until interrupted. Default: yes in a script, no in a notebook, where the returned
        :class:`Server` displays the app and has ``stop()``.

    The current choices are kept in the address bar, so a view can be bookmarked or shared.
    """
    app = create_app(builder, controls, title=title, subtitle=subtitle, layout=layout, refresh=refresh, theme=theme, theme_toggle=theme_toggle)
    port = _free_port(host, port)
    server = Server(app, host, port)._start()
    notebook = _page.in_notebook()
    if block is None:
        block = not notebook
    if not block:
        return server
    print(f"charmi app running at {server.url} (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(server.url)
    try:
        while server._thread.is_alive():
            time.sleep(0.3)
    except KeyboardInterrupt:
        server.stop()
    return None
