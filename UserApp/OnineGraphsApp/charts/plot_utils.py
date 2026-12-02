from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

sns.set_theme(style="whitegrid", context="talk")


def chart_note(text: str) -> None:
    """Short explanatory note shown before a chart."""
    if text:
        st.markdown(text)


def show_fig(fig=None) -> None:
    if fig is None:
        fig = plt.gcf()
    st.pyplot(fig)
    plt.close(fig)


def new_fig(figsize=(12, 5)):
    return plt.subplots(figsize=figsize)
