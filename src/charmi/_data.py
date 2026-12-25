"""Turn the many shapes of input (DataFrame, dict, list, array) into x values and named series."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd

from ._serialize import clean


def is_frame(obj: Any) -> bool:
    return isinstance(obj, (pd.DataFrame, pd.Series)) or (hasattr(obj, "to_pandas") and hasattr(obj, "columns"))


def as_frame(obj: Any) -> pd.DataFrame:
    """pandas DataFrame or Series, Polars or anything else with ``to_pandas()``."""
    if isinstance(obj, pd.DataFrame):
        return obj
    if isinstance(obj, pd.Series):
        return obj.to_frame(obj.name if obj.name is not None else "value")
    if hasattr(obj, "to_pandas"):
        return obj.to_pandas()
    return pd.DataFrame(obj)


def column(df: pd.DataFrame, name: Any) -> pd.Series:
    if name not in df.columns:
        raise KeyError(f"no column {name!r}; available: {', '.join(map(str, df.columns))}")
    return df[name]


def values(v: Any) -> list:
    """Any sequence or array as a list. Strings and scalars are rejected."""
    if isinstance(v, (str, bytes)) or not isinstance(v, Iterable):
        raise TypeError(f"expected a sequence of values, got {v!r}")
    if isinstance(v, (pd.Series, pd.Index)):
        return list(v)
    if isinstance(v, np.ndarray):
        return list(pd.Index(v)) if v.dtype.kind == "M" else v.tolist()
    return list(v)


def pick(df: pd.DataFrame | None, v: Any) -> list:
    """A column name (when there is a DataFrame) or raw values."""
    if df is not None and (isinstance(v, str) or (not isinstance(v, Iterable) and v in df.columns)):
        return values(column(df, v))
    return values(v)


def numbers(v: Any) -> list[float]:
    """Values as finite floats, with missing ones dropped."""
    a = pd.to_numeric(pd.Series(values(v)), errors="raise").to_numpy(dtype=float, na_value=np.nan)
    return a[np.isfinite(a)].tolist()


def numeric_columns(df: pd.DataFrame, exclude: Iterable[Any] = ()) -> list:
    skip = set(exclude)
    return [c for c in df.columns if c not in skip and pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]


def axis_type(x: list) -> str:
    """'time' for dates, 'value' for numbers, otherwise 'category'."""
    known = [v for v in x if not (v is None or v is pd.NaT or (isinstance(v, float) and v != v))]
    if not known:
        return "category"
    kind = pd.api.types.infer_dtype(known, skipna=True)
    if kind in ("datetime", "datetime64", "date"):
        return "time"
    if kind in ("integer", "floating", "mixed-integer-float", "decimal"):
        return "value"
    return "category"


def labels(x: list) -> list[str]:
    """Category labels. Whole floats lose their '.0'."""
    out = []
    for v in clean(x):
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        out.append("–" if v is None else str(v))
    return out


def split(df: pd.DataFrame, x: Any, y: Any, by: Any) -> tuple[list, dict[str, list]]:
    """Long format to one aligned series per value of ``by``."""
    for c in (x, y, by):
        column(df, c)
    sub = df[[x, by, y]].dropna(subset=[x, by])
    if sub.duplicated([x, by]).any():
        raise ValueError(
            f"several rows share the same {x!r} and {by!r}; aggregate first, "
            f"for example df.groupby([{x!r}, {by!r}], as_index=False)[{y!r}].mean()"
        )
    xs = list(pd.unique(sub[x]))
    if axis_type(xs) != "category":
        xs = sorted(xs)
    names = list(pd.unique(sub[by]))
    wide = sub.pivot(index=x, columns=by, values=y).reindex(index=xs, columns=names)
    return list(wide.index), {str(clean(n)): wide[n].tolist() for n in names}


def xy(fn: str, data: Any, x: Any, y: Any, by: Any = None) -> tuple[pd.DataFrame | None, list, dict[str, list]]:
    """Resolve the shared ``(data, x, y, by)`` signature to ``(frame, x values, {name: y values})``.

    A single unnamed series has the name ``""``.
    """
    if data is not None and is_frame(data):
        df = as_frame(data)
        if by is not None:
            if x is None or not isinstance(y, str):
                raise ValueError(f"{fn}(): by= needs column names for both x and y")
            return df, *split(df, x, y, by)
        x_vals = list(df.index) if x is None else pick(df, x)
        if y is None:
            cols = numeric_columns(df, [x] if isinstance(x, str) else [])
            if not cols:
                raise ValueError(f"{fn}(): no numeric columns to plot")
            series = {str(c): values(df[c]) for c in cols}
        elif isinstance(y, dict):
            series = {str(k): pick(df, v) for k, v in y.items()}
        elif isinstance(y, (list, tuple)) and y and all(isinstance(c, str) for c in y):
            series = {c: values(column(df, c)) for c in y}
        else:
            series = {y if isinstance(y, str) else "": pick(df, y)}
    else:
        if by is not None:
            raise ValueError(f"{fn}(): by= needs a DataFrame")
        df = None
        if data is None:                      # keywords only: x=, y=
            x_vals, raw = x, y
        elif x is None and y is None:         # one list: plot it against its position
            x_vals, raw = None, data
        else:                                 # positional: fn(x_values, y_values)
            x_vals, raw = data, x if y is None else y
        if raw is None:
            raise ValueError(f"{fn}(): pass a DataFrame, or x values and y values")
        series = {str(k): values(v) for k, v in raw.items()} if isinstance(raw, dict) else {"": values(raw)}
        n = max((len(v) for v in series.values()), default=0)
        x_vals = list(range(n)) if x_vals is None else values(x_vals)
    for name, v in series.items():
        if len(v) != len(x_vals):
            raise ValueError(f"{fn}(): series {name or 'y'!r} has {len(v)} values but x has {len(x_vals)}")
    return df, x_vals, series


def nest(df: Any, path: list[str], value: str) -> list[dict]:
    """Rows to a nested ``name / value / children`` tree, one level per column in ``path``."""
    df = as_frame(df)
    for c in [*path, value]:
        column(df, c)

    def level(sub: pd.DataFrame, cols: list[str]) -> list[dict]:
        out = []
        for name, g in sub.groupby(cols[0], sort=False):
            node: dict[str, Any] = {"name": str(clean(name)), "value": float(g[value].sum())}
            if len(cols) > 1:
                node["children"] = level(g, cols[1:])
            out.append(node)
        return out

    return level(df, list(path))
