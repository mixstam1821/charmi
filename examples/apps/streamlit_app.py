"""charmi charts inside Streamlit. Needs a Streamlit with st.iframe (tested with 1.69).

On older versions use st.components.v1.html(fig.to_html(embed=True), height=520).

    streamlit run examples/apps/streamlit_app.py
"""

import numpy as np
import pandas as pd
import streamlit as st

import charmi as ch


def show(fig):
    st.iframe(fig.to_html(embed=True))


st.title("charmi in Streamlit")

df = pd.DataFrame({"month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"], "sales": [820, 932, 901, 934, 1290, 1330], "costs": [400, 500, 450, 600, 700, 650]})

# A Streamlit widget changes the chart by rerunning the script.
kind = st.radio("Chart", ["bar", "line"], horizontal=True)
show(getattr(ch, kind)(df, "month", ["sales", "costs"], title=f"A {kind} chart"))

# charmi's own controls run in the browser, without a rerun.
left, right = st.columns(2)
with left:
    show(ch.pie(df, "month", tabs=["sales", "costs"], donut=True, title="With charmi tabs"))
with right:
    show(ch.surface(lambda x, y: np.sin(x) * np.cos(y), x=(-3, 3), y=(-3, 3), title="3D"))
