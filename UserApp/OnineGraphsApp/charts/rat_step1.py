from __future__ import annotations

import numpy as np
import pandas as pd
import seaborn as sns

from charts import captions as cap
from charts.metrics import build_timeline_tables, enrich_sessions
from charts.plot_utils import chart_note, new_fig, show_fig


def render_step1(rat: str, sessions: pd.DataFrame) -> None:
    df = enrich_sessions(sessions, step=1)
    if df.empty:
        return

    events_df, chains_df = build_timeline_tables(df)

    _plot_feeder_triggers(df)
    _plot_triggers_per_min(df)
    _plot_approaches(df)
    _plot_chain_efficiency(df)
    _plot_feeder_approach_per_trigger(df)
    _plot_stacked_pedal_approaches(df)
    _plot_favorite_pedal_index(df)
    _plot_presses_by_side(df)
    _plot_press_conversion(df)
    _plot_presses_vs_triggers(df)

    if not events_df.empty:
        _plot_event_counts(events_df)
        _plot_cum_feeder_commands(events_df)
    if not chains_df.empty:
        _plot_unlock_to_food(chains_df)
        _plot_pedal_to_food(chains_df)
        _plot_chain_side(chains_df)
        _plot_unlock_by_chain_index(chains_df)
    if not events_df.empty:
        _plot_feeder_intervals(events_df)
        _plot_event_heatmap(events_df)


def _plot_feeder_triggers(df: pd.DataFrame) -> None:
    chart_note(cap.S1_FEEDER_TRIGGERS)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="feeder_triggers", marker="o", linewidth=2, ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Feeder triggers over sessions")
    ax.set_xlabel("Session")
    fig.tight_layout()
    show_fig(fig)


def _plot_triggers_per_min(df: pd.DataFrame) -> None:
    chart_note(cap.S1_TRIGGERS_PER_MIN)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="triggers_per_min", marker="o", color="darkgreen", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Feeder triggers per minute")
    fig.tight_layout()
    show_fig(fig)


def _plot_approaches(df: pd.DataFrame) -> None:
    chart_note(cap.S1_APPROACHES)
    melted = df.melt(
        id_vars=["session_idx", "session_dt_label"],
        value_vars=["left_pedal_approaches", "right_pedal_approaches", "feeder_approaches"],
        var_name="metric",
        value_name="count",
    )
    fig, ax = new_fig((12, 6))
    sns.lineplot(data=melted, x="session_idx", y="count", hue="metric", marker="o", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Approaches by session")
    fig.tight_layout()
    show_fig(fig)


def _plot_chain_efficiency(df: pd.DataFrame) -> None:
    chart_note(cap.S1_CHAIN_EFFICIENCY)
    fig, ax = new_fig()
    sns.barplot(data=df, x="session_idx", y="trigger_per_pedal_approach", ax=ax, color="steelblue")
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Chain efficiency per session")
    fig.tight_layout()
    show_fig(fig)


def _plot_feeder_approach_per_trigger(df: pd.DataFrame) -> None:
    chart_note(cap.S1_FEEDER_PER_TRIGGER)
    fig, ax = new_fig()
    sns.barplot(data=df, x="session_idx", y="feeder_approach_per_trigger", ax=ax, color="tomato")
    ax.set_xticks(range(len(df)))
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Feeder approaches per trigger")
    fig.tight_layout()
    show_fig(fig)


def _plot_stacked_pedal_approaches(df: pd.DataFrame) -> None:
    chart_note(cap.S1_STACKED_APPROACHES)
    fig, ax = new_fig()
    x = np.arange(len(df))
    ax.bar(x, df["left_pedal_approaches"], label="left", color="#4c72b0")
    ax.bar(x, df["right_pedal_approaches"], bottom=df["left_pedal_approaches"], label="right", color="#dd8452")
    ax.set_xticks(x)
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Left vs right pedal approaches")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_favorite_pedal_index(df: pd.DataFrame) -> None:
    chart_note(cap.S1_FAVORITE_PEDAL)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="favorite_pedal_index", marker="o", color="purple", ax=ax)
    ax.axhline(0, color="gray", linestyle="--")
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Favorite pedal index from approaches")
    fig.tight_layout()
    show_fig(fig)


def _plot_presses_by_side(df: pd.DataFrame) -> None:
    chart_note(cap.S1_PRESSES_BY_SIDE)
    fig, ax = new_fig()
    x = np.arange(len(df))
    width = 0.35
    ax.bar(x - width / 2, df["left_pedal_presses"].fillna(0), width, label="left", color="#55a868")
    ax.bar(x + width / 2, df["right_pedal_presses"].fillna(0), width, label="right", color="#c44e52")
    ax.set_xticks(x)
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Pedal presses by side")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_press_conversion(df: pd.DataFrame) -> None:
    chart_note(cap.S1_PRESS_CONVERSION)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="press_per_pedal_approach", marker="o", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Presses per pedal approach")
    fig.tight_layout()
    show_fig(fig)


def _plot_presses_vs_triggers(df: pd.DataFrame) -> None:
    chart_note(cap.S1_PRESSES_VS_TRIGGERS)
    fig, ax = new_fig((8, 6))
    sns.scatterplot(data=df, x="total_presses", y="feeder_triggers", hue="has_timeline", s=140, ax=ax)
    ax.set_title("Presses vs feeder triggers")
    fig.tight_layout()
    show_fig(fig)


def _plot_event_counts(events_df: pd.DataFrame) -> None:
    chart_note(cap.S1_EVENT_COUNTS)
    fig, ax = new_fig((10, 5))
    sns.countplot(data=events_df, x="event_type", hue="session_label", ax=ax)
    ax.set_title("Timeline event counts by type")
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    show_fig(fig)


def _plot_cum_feeder_commands(events_df: pd.DataFrame) -> None:
    chart_note(cap.S1_CUM_COMMANDS)
    fc = events_df[events_df["event_type"] == "feeder_command_sent"].copy()
    if fc.empty:
        return
    fig, ax = new_fig((12, 6))
    for label, g in fc.groupby("session_label"):
        g = g.sort_values("t_rel_seconds")
        ax.plot(g["t_rel_seconds"] / 60.0, np.arange(1, len(g) + 1), marker="o", label=label)
    ax.set_title("Cumulative feeder commands over session time")
    ax.set_xlabel("Minutes from start")
    ax.set_ylabel("Cumulative commands")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)
    fig.tight_layout()
    show_fig(fig)


def _plot_unlock_to_food(chains_df: pd.DataFrame) -> None:
    chart_note(cap.S1_UNLOCK_TO_FOOD)
    fig, ax = new_fig((12, 6))
    sns.boxplot(data=chains_df, x="session_label", y="dt_feeder_unlock_to_food_sec", ax=ax)
    sns.stripplot(data=chains_df, x="session_label", y="dt_feeder_unlock_to_food_sec", color="black", alpha=0.5, ax=ax)
    ax.set_title("Reaction: feeder unlock → food command")
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    show_fig(fig)


def _plot_pedal_to_food(chains_df: pd.DataFrame) -> None:
    chart_note(cap.S1_PEDAL_TO_FOOD)
    fig, ax = new_fig((12, 6))
    sns.boxplot(data=chains_df, x="session_label", y="dt_pedal_to_food_sec", ax=ax)
    sns.stripplot(data=chains_df, x="session_label", y="dt_pedal_to_food_sec", color="black", alpha=0.5, ax=ax)
    ax.set_title("Reaction: pedal approach → food command")
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    show_fig(fig)


def _plot_chain_side(chains_df: pd.DataFrame) -> None:
    chart_note(cap.S1_CHAIN_SIDE)
    fig, ax = new_fig()
    sns.countplot(data=chains_df, x="from_side", hue="session_label", ax=ax)
    ax.set_title("Side usage in successful chains")
    fig.tight_layout()
    show_fig(fig)


def _plot_unlock_by_chain_index(chains_df: pd.DataFrame) -> None:
    chart_note(cap.S1_UNLOCK_BY_CHAIN)
    fig, ax = new_fig((12, 6))
    sns.lineplot(
        data=chains_df,
        x="chain_index",
        y="dt_feeder_unlock_to_food_sec",
        hue="session_label",
        marker="o",
        ax=ax,
    )
    ax.set_title("Feeder unlock → food time across chain index")
    fig.tight_layout()
    show_fig(fig)


def _plot_feeder_intervals(events_df: pd.DataFrame) -> None:
    chart_note(cap.S1_FEEDER_INTERVALS)
    fc = events_df[events_df["event_type"] == "feeder_command_sent"].copy()
    if fc.empty:
        return
    fig, ax = new_fig((12, 6))
    for label, g in fc.groupby("session_label"):
        g = g.sort_values("t_rel_seconds")
        if len(g) < 2:
            continue
        intervals = g["t_rel_seconds"].diff().dropna()
        sns.histplot(intervals, kde=True, ax=ax, alpha=0.35, label=label)
    ax.set_title("Distribution of intervals between feeder commands")
    ax.legend(fontsize=8)
    fig.tight_layout()
    show_fig(fig)


def _plot_event_heatmap(events_df: pd.DataFrame) -> None:
    chart_note(cap.S1_EVENT_HEATMAP)
    ev = events_df.copy()
    ev["minute_bin"] = (ev["t_rel_seconds"] // 120) * 2
    pivot = ev.groupby(["session_label", "minute_bin"]).size().unstack(fill_value=0)
    if pivot.empty:
        return
    fig, ax = new_fig((12, max(4, len(pivot) * 0.5)))
    sns.heatmap(pivot, cmap="YlGnBu", annot=True, fmt="d", ax=ax)
    ax.set_title("Event density over session time (2-minute bins)")
    fig.tight_layout()
    show_fig(fig)
