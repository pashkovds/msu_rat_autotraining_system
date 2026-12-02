import streamlit as st

from charts.rat_step1 import render_step1
from charts.rat_step2 import render_step2
from charts.rat_step3 import render_step3


def render_rat_section(step: int, rat: str, sessions) -> None:
    st.markdown(f"### Rat **{rat}**")

    if sessions.empty:
        st.warning(f"No data for {rat} at step {step}.")
        return

    st.caption(f"Sessions: **{len(sessions)}**")

    if step == 1:
        render_step1(rat, sessions)
    elif step == 2:
        render_step2(rat, sessions)
    elif step == 3:
        render_step3(rat, sessions)
    elif step == 4:
        st.info("Step 4 charts will be added when S3 data becomes available.")
    else:
        st.warning(f"Step {step} is not supported.")
