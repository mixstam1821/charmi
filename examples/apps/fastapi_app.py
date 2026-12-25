"""charmi pages inside your own FastAPI app.

    uvicorn examples.apps.fastapi_app:app
"""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

import charmi as ch

app = FastAPI()
SALES = {"EU": [12, 15, 14, 19], "US": [22, 21, 25, 24]}


@app.get("/api/sales/{region}")
def sales(region: str) -> list[int]:
    return SALES[region]


# An interactive page at /explore, next to your own routes.
ch.mount(app, lambda region, kind: getattr(ch, kind)(["Q1", "Q2", "Q3", "Q4"], SALES[region], title=region),
         {"region": ["EU", "US"], "kind": ["bar", "line"]}, path="/explore", title="Sales")


# A static page is just a string.
@app.get("/report", response_class=HTMLResponse)
def report() -> str:
    return ch.dashboard([ch.bar(["Q1", "Q2", "Q3", "Q4"], SALES, stacked=True)], title="Report").to_html()
