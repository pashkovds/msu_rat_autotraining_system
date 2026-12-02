import streamlit as st

from data.last_day_summary import build_last_day_table, format_date_en
from data.loader import load_sessions_all_steps


def render_last_session_summary() -> None:
    sessions = load_sessions_all_steps(exclude_kamilya=True)
    display_date, table, is_today = build_last_day_table(sessions)

    st.header("Completed Today")

    if display_date is None or table.empty:
        st.info("No experiment data available.")
        return

    if is_today:
        st.caption(
            f"Date: **{format_date_en(display_date)}** · all rats trained on this day · "
            f"rewards = feeder triggers per session"
        )
    else:
        st.info(
            f"No sessions today, showing the latest available day "
            f"(**{format_date_en(display_date)}**)."
        )
        st.caption("Rewards = feeder triggers per session")

    st.dataframe(table, use_container_width=True, hide_index=True)
