import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest

from charmi import js
from charmi._serialize import dumps


def test_numpy_pandas_and_dates():
    v = [np.int64(3), np.float32(0.5), np.bool_(True), pd.Timestamp("2024-05-01"), pd.Timestamp("2024-05-01 06:30"),
         np.datetime64("2024-01-02"), dt.date(2024, 1, 3), pd.Period("2024-01", "M")]
    assert json.loads(dumps(v)) == [3, 0.5, True, "2024-05-01", "2024-05-01T06:30:00", "2024-01-02", "2024-01-03", "2024-01"]


@pytest.mark.parametrize("missing", [float("nan"), float("inf"), np.nan, pd.NaT, pd.NA, None])
def test_missing_values_become_null(missing):
    assert dumps([missing]) == "[null]"


def test_timezone_keeps_wall_time():
    assert dumps(pd.Timestamp("2024-01-01 12:00", tz="Europe/Athens")) == '"2024-01-01T12:00:00"'


def test_script_tags_cannot_break_out():
    assert "</script" not in dumps({"a": "</script><script>alert(1)", "b": js("function(){return '</script>'}")}).lower()


def test_js_is_emitted_as_code():
    assert dumps({"f": js("x => x"), "s": "x => x"}) == '{"f":x => x,"s":"x => x"}'


def test_unknown_types_are_named():
    with pytest.raises(TypeError, match="object"):
        dumps(object())
