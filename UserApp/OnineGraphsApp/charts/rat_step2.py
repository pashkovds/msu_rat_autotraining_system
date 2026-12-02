from __future__ import annotations

import numpy as np
import pandas as pd
import seaborn as sns

from charts import captions as cap
from charts.metrics import enrich_sessions
from charts.plot_utils import chart_note, new_fig, show_fig


def render_step2(rat: str, sessions: pd.DataFrame) -> None:
    df = enrich_sessions(sessions, step=2)
    if df.empty:
        return

    _plot_feeder_triggers(df)
    _plot_rates(df)
    _plot_stacked_presses(df)
    _plot_reward_per_press(df)
    _plot_presses_vs_triggers(df)
    _plot_triggers_vs_cum_time(df)
    _plot_approaches_step2(df)
    _plot_efficiency_vs_cum_time(df)
    _plot_cum_rewards(df)


def _plot_feeder_triggers(df: pd.DataFrame) -> None:
    chart_note(cap.S2_FEEDER_TRIGGERS)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="feeder_triggers", marker="o", linewidth=2, ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Feeder triggers over sessions (Step 2)")
    fig.tight_layout()
    show_fig(fig)


def _plot_rates(df: pd.DataFrame) -> None:
    chart_note(cap.S2_RATES)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="triggers_per_min", marker="o", label="triggers/min", ax=ax)
    sns.lineplot(data=df, x="session_idx", y="presses_per_min", marker="s", label="presses/min", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Triggers/min and Presses/min over sessions")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_stacked_presses(df: pd.DataFrame) -> None:
    chart_note(cap.S2_STACKED_PRESSES)
    fig, ax = new_fig()
    x = np.arange(len(df))
    ax.bar(x, df["left_pedal_presses"].fillna(0), label="left", color="#4c72b0")
    ax.bar(
        x,
        df["right_pedal_presses"].fillna(0),
        bottom=df["left_pedal_presses"].fillna(0),
        label="right",
        color="#dd8452",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Left vs Right pedal presses")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_reward_per_press(df: pd.DataFrame) -> None:
    chart_note(cap.S2_REWARD_PER_PRESS)
    fig, ax = new_fig()
    sns.lineplot(data=df, x="session_idx", y="reward_per_press", marker="o", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Reward per press over sessions")
    fig.tight_layout()
    show_fig(fig)


def _plot_presses_vs_triggers(df: pd.DataFrame) -> None:
    chart_note(cap.S2_PRESSES_VS_TRIGGERS)
    fig, ax = new_fig((8, 6))
    max_val = max(df["total_presses"].max(), df["feeder_triggers"].max(), 1)
    sns.regplot(data=df, x="total_presses", y="feeder_triggers", scatter_kws={"s": 120}, ax=ax)
    ax.plot([0, max_val], [0, max_val], "r--", label="ideal y=x")
    ax.set_title("Total presses vs feeder triggers")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_triggers_vs_cum_time(df: pd.DataFrame) -> None:
    chart_note(cap.S2_TRIGGERS_VS_CUM_TIME)
    fig, ax = new_fig()
    x = np.concatenate([[0.0], df["training_minutes_cum"].to_numpy()])
    y = np.concatenate([[0], df["feeder_triggers"].to_numpy()])
    ax.plot(x, y, marker="o")
    max_m = df["training_minutes_cum"].max()
    step = 20 if max_m <= 300 else max(20, int(max_m // 15))
    ax.set_xticks(np.arange(0, max_m + step, step))
    ax.set_title("Non-cumulative triggers vs cumulative training time")
    ax.set_xlabel("Cumulative training minutes")
    ax.set_ylabel("Feeder triggers (per session)")
    fig.tight_layout()
    show_fig(fig)


def _plot_approaches_step2(df: pd.DataFrame) -> None:
    chart_note(cap.S2_APPROACHES)
    melted = df.melt(
        id_vars=["session_idx", "session_dt_label"],
        value_vars=["left_pedal_presses", "right_pedal_presses", "feeder_approaches"],
        var_name="metric",
        value_name="count",
    )
    fig, ax = new_fig((12, 6))
    sns.lineplot(data=melted, x="session_idx", y="count", hue="metric", marker="o", ax=ax)
    ax.set_xticks(df["session_idx"])
    ax.set_xticklabels(df["session_dt_label"], rotation=35, ha="right")
    ax.set_title("Presses and feeder approaches by session (Step 2)")
    fig.tight_layout()
    show_fig(fig)


def _plot_efficiency_vs_cum_time(df: pd.DataFrame) -> None:
    chart_note(cap.S2_EFFICIENCY)
    fig, ax = new_fig()
    x = np.concatenate([[0.0], df["training_minutes_cum"].to_numpy()])
    y = np.concatenate([[0.0], df["session_efficiency"].fillna(0).to_numpy()])
    ax.plot(x, y, marker="o")
    ax.axhline(1.0, color="gray", linestyle="--", label="efficiency = 1")
    ax.set_title("Session efficiency vs cumulative training minutes")
    ax.set_xlabel("Cumulative training minutes")
    ax.set_ylabel("(L+R presses) / (L+R approaches)")
    ax.legend()
    fig.tight_layout()
    show_fig(fig)


def _plot_cum_rewards(df: pd.DataFrame) -> None:
    chart_note(cap.S2_CUM_REWARDS)
    fig, ax = new_fig()
    x = np.concatenate([[0.0], df["training_minutes_cum"].to_numpy()])
    y = np.concatenate([[0], df["rewards_cum"].to_numpy()])
    ax.plot(x, y, marker="o", color="darkgreen")
    max_m = df["training_minutes_cum"].max()
    step = 10 if max_m > 100 else 5
    ax.set_xticks(np.arange(0, max_m + step, step))
    ax.set_title("Cumulative rewards vs cumulative training time")
    ax.set_xlabel("Cumulative training minutes")
    ax.set_ylabel("Cumulative feeder triggers")
    fig.tight_layout()
    show_fig(fig)
