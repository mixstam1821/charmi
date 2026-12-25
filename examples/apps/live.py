"""A page that refreshes itself every two seconds.

    python examples/apps/live.py
"""

import os
import time
from collections import deque

import pandas as pd

import charmi as ch

HISTORY = deque(maxlen=120)


def build():
    HISTORY.append((pd.Timestamp.now(), os.getloadavg()[0]))   # load average: Linux and macOS
    times, load = zip(*HISTORY)
    return ch.row(
        ch.line(list(times), list(load), title="System load", y_min=0),
        ch.gauge(round(load[-1], 2), max_val=os.cpu_count() or 1, title=time.strftime("Now, %H:%M:%S")),
        columns=[3, 1],
    )


if __name__ == "__main__":
    ch.serve(build, title="Live system load", refresh=2)
