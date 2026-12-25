"""Python values -> JavaScript source, safely."""

from __future__ import annotations

import datetime as _dt
import json
import math
import re
import uuid
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd


class JS(str):
    """A string that is JavaScript source rather than text."""

    __slots__ = ()


def js(code: str) -> JS:
    """Mark ``code`` as JavaScript so it is emitted as executable source.

    Use it wherever ECharts accepts a callback::

        fig.update(tooltip={"formatter": ch.js("p => p.name + ': ' + p.value")})
    """
    return JS(code)


def _date(v: Any) -> str:
    # Wall-clock time, no UTC offset: the chart shows the times that are in the data,
    # not the times converted to whatever zone the reader's browser is in.
    if isinstance(v, _dt.datetime):
        v = v.replace(tzinfo=None)
        midnight = v.time() == _dt.time(0)
        return v.strftime("%Y-%m-%d") if midnight else v.isoformat(sep="T", timespec="milliseconds" if v.microsecond else "seconds")
    return v.isoformat()


def clean(v: Any) -> Any:
    """Convert numpy / pandas / datetime values to JSON-ready ones; NaN and NaT become null."""
    if v is None or isinstance(v, (str, bool, int)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {(k if type(k) is str else str(clean(k))): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set, range)):
        return [clean(x) for x in v]
    if isinstance(v, np.ndarray):
        return clean(v.tolist()) if v.dtype.kind != "M" else [clean(x) for x in pd.DatetimeIndex(v.ravel())]
    if isinstance(v, (pd.Series, pd.Index)):
        return [clean(x) for x in v.tolist()]
    if v is pd.NaT or v is pd.NA:
        return None
    if isinstance(v, np.datetime64):
        return clean(pd.Timestamp(v))
    if isinstance(v, np.generic):
        return clean(v.item())
    if isinstance(v, (_dt.datetime, _dt.date, _dt.time)):
        return _date(v)
    if isinstance(v, Decimal):
        return clean(float(v))
    if isinstance(v, (pd.Period, pd.Interval, pd.Timedelta, uuid.UUID)):
        return str(v)
    if hasattr(v, "tolist"):
        return clean(v.tolist())
    raise TypeError(f"charmi cannot put a {type(v).__name__} into a chart; convert it to a number or a string first")


def dumps(obj: Any) -> str:
    """Serialise to a JavaScript literal that is safe inside a ``<script>`` tag."""
    mark = f"@@js{uuid.uuid4().hex}@@"
    code: list[str] = []

    def lift(v: Any) -> Any:
        if isinstance(v, JS):
            code.append(re.sub(r"</(script)", r"<\\/\1", v, flags=re.I))
            return f"{mark}{len(code) - 1}"
        if isinstance(v, dict):
            return {k: lift(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [lift(x) for x in v]
        return v

    text = json.dumps(clean(lift(obj)), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return re.sub(f'"{mark}(\\d+)"', lambda m: code[int(m.group(1))], text)
