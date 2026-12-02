import streamlit as st

from charts import render_comparison_section, render_rat_section
from config import APP_LOGIN, APP_PASSWORD, S3_BUCKET_NAME, STEPS, STEP_PREFIXES
from data import (
    S3ConfigError,
    list_rats,
    load_all_sessions,
    load_rat_sessions,
    s3_configured,
    step_dir_exists,
    step_source_label,
)
from views import render_last_session_summary

st.set_page_config(
    page_title="Online Graphs",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_state() -> None:
    defaults = {
        "authenticated": False,
        "username": "",
        "selected_step": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _logout() -> None:
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.selected_step = None


def _login_page() -> None:
    st.title("Sign In")
    st.caption("Experiment Results Dashboard")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign In", use_container_width=True)

    if submitted:
        if username == APP_LOGIN and password == APP_PASSWORD:
            st.session_state.authenticated = True
            st.session_state.username = username
            st.rerun()
        else:
            st.error("Invalid username or password")


def _step_selection_page() -> None:
    st.title("Select Step")
    st.caption("Data is loaded from S3 (read-only).")

    if not s3_configured():
        st.error("S3 is not configured: set `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` in `.env`.")
        return

    try:
        cols = st.columns(len(STEPS))
        for step, col in zip(STEPS, cols):
            with col:
                prefixes = STEP_PREFIXES.get(step, [])
                has_data = step_dir_exists(step)
                rats = list_rats(step) if has_data else []
                label = f"Step {step}"
                if has_data and rats:
                    label += f"\n\n({len(rats)} rats)"
                elif prefixes and not has_data:
                    label += "\n\n(no data)"
                elif not prefixes:
                    label += "\n\n(not configured)"
                else:
                    label += "\n\n(no data)"

                if st.button(label, use_container_width=True, disabled=not has_data):
                    st.session_state.selected_step = step
                    st.rerun()
    except S3ConfigError as exc:
        st.error(str(exc))
        return

    st.caption(f"Bucket: `{S3_BUCKET_NAME}` (read-only)")
    with st.expander("Prefixes by Step"):
        for step in STEPS:
            st.markdown(f"**Step {step}:** `{', '.join(STEP_PREFIXES.get(step, [])) or '—'}`")

    st.divider()
    render_last_session_summary()


def _graphs_page(step: int) -> None:
    rats = list_rats(step)
    all_sessions = load_all_sessions(step, exclude_kamilya=True)

    st.title(f"Step {step}")
    st.caption(f"Source: {step_source_label(step)}")

    if not rats:
        st.warning("No data available for this step.")
        return

    if step == 1:
        render_comparison_section(step, all_sessions)
        st.divider()

    st.header("Rat-Level Charts")
    tabs = st.tabs(rats)
    for rat, tab in zip(rats, tabs):
        with tab:
            sessions = load_rat_sessions(step, rat, include_kamilya=False)
            render_rat_section(step, rat, sessions)


def _sidebar() -> None:
    with st.sidebar:
        st.write(f"👤 {st.session_state.username}")
        if st.session_state.selected_step is not None:
            st.write(f"Step: **{st.session_state.selected_step}**")
            if st.button("← Select another step", use_container_width=True):
                st.session_state.selected_step = None
                st.rerun()
        if st.button("Refresh data", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        if st.button("Sign out", use_container_width=True):
            _logout()
            st.rerun()


def main() -> None:
    _init_state()

    if not st.session_state.authenticated:
        _login_page()
        return

    _sidebar()

    if st.session_state.selected_step is None:
        _step_selection_page()
        return

    _graphs_page(st.session_state.selected_step)


if __name__ == "__main__":
    main()
