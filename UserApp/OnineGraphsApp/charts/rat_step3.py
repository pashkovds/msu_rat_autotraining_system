from __future__ import annotations

import numpy as np
import pandas as pd
import seaborn as sns

from charts import captions as cap
from charts.metrics import build_step3_tables
from charts.plot_utils import chart_note, new_fig, show_fig


def render_step3(rat: str, sessions: pd.DataFrame) -> None:
    if sessions.empty:
        return

    session_df, trial_df = build_step3_tables(sessions)
    if trial_df.empty and session_df.empty:
        return

    if not trial_df.empty:
        _plot_light_windows(trial_df, session_df)
        _plot_approach_latency(trial_df, session_df)

    if not session_df.empty:
        _plot_feeder_triggers(session_df)
        _plot_press_shares(trial_df, session_df)


def _plot_light_windows(trial_df: pd.DataFrame, session_df: pd.DataFrame) -> None:
    chart_note(cap.S3_LIGHT_WINDOWS)
    plot_trials = trial_df.copy()
    plot_trials["status"] = np.where(
        plot_trials["is_success"], "press + reward", "no rewarded press"
    )
    session_order = session_df["session_label"].tolist()
    y_map = {label: idx for idx, label in enumerate(session_order)}
    plot_trials["session_y"] = plot_trials["session_label"].map(y_map)

    fig, ax = new_fig((14, max(4, len(session_order) * 0.6)))
    colors = {"press + reward": "#2ca02c", "no rewarded press": "#bdbdbd"}
    for status, sub in plot_trials.groupby("status"):
        ax.scatter(
            sub["trial_idx"],
            sub["session_y"],
            s=130,
            color=colors[status],
            edgecolor="black" if status == "press + reward" else "none",
            linewidth=0.8,
            label=status,
            alpha=0.9,
        )

    ax.set_yticks(range(len(session_order)))
    ax.set_yticklabels(session_order)
    ax.set_xlabel("Light-window index within session")
    ax.set_ylabel("Session")
    ax.set_title("Step 3: all light windows and rewarded windows")
    ax.set_xlim(0.5, trial_df["trial_idx"].max() + 1.5)
    ax.grid(axis="x", alpha=0.25)
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")

    for _, row in session_df.iterrows():
        y = y_map[row["session_label"]]
        ax.text(
            trial_df["trial_idx"].max() + 0.8,
            y,
            f"{int(row['n_success'])}/{int(row['n_light_windows'])}",
            va="center",
            fontsize=11,
        )

    fig.tight_layout()
    show_fig(fig)


def _plot_approach_latency(trial_df: pd.DataFrame, session_df: pd.DataFrame) -> None:
    chart_note(cap.S3_APPROACH_LATENCY)
    approach_lat = trial_df[trial_df["pedal_approach_latency_sec"].notna()].copy()
    if approach_lat.empty:
        return

    order = session_df["session_label"].tolist()
    fig, ax = new_fig((12, 6))
    sns.boxplot(
        data=approach_lat,
        x="session_label",
        y="pedal_approach_latency_sec",
        order=order,
        ax=ax,
        color="lightgreen",
    )
    sns.stripplot(
        data=approach_lat,
        x="session_label",
        y="pedal_approach_latency_sec",
        order=order,
        color="black",
        alpha=0.65,
        size=7,
        ax=ax,
    )

    min_window = session_df["light_window_min_config"].dropna().min()
    max_window = session_df["light_window_max_config"].dropna().max()
    if np.isfinite(min_window) and np.isfinite(max_window):
        ax.axhspan(min_window, max_window, color="orange", alpha=0.12, label="light window range")

    ax.set_xlabel("Session")
    ax.set_ylabel("Seconds from light-on to pedal approach")
    ax.set_title("Step 3: response latency to pedal approach")
    ax.tick_params(axis="x", rotation=35)
    ax.legend(loc="upper right")
    fig.tight_layout()
    show_fig(fig)


def _plot_feeder_triggers(session_df: pd.DataFrame) -> None:
    chart_note(cap.S3_FEEDER_TRIGGERS)
    fig, ax = new_fig()
    x = np.arange(len(session_df))
    ax.bar(x, session_df["feeder_triggers"], alpha=0.25, color="steelblue")
    ax.plot(x, session_df["feeder_triggers"], marker="o", color="darkgreen", linewidth=2)
    for i, val in enumerate(session_df["feeder_triggers"]):
        ax.text(i, val + 0.3, str(int(val)), ha="center", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(session_df["session_label"], rotation=35, ha="right")
    ax.set_title("Step 3: feeder triggers by session")
    fig.tight_layout()
    show_fig(fig)


def _plot_press_shares(trial_df: pd.DataFrame, session_df: pd.DataFrame) -> None:
    chart_note(cap.S3_PRESS_SHARES)
    if trial_df.empty:
        return

    press_share_rows = []
    for _, session in session_df.iterrows():
        sub = trial_df[trial_df["session_label"] == session["session_label"]]
        presses_light_on = int(sub["is_success"].sum())
        presses_light_off = int(sub["ignored_presses"].sum())
        total_from_timeline = presses_light_on + presses_light_off
        total_from_summary = int(session.get("total_presses", 0) or 0)
        total_presses = max(total_from_timeline, total_from_summary)
        unclassified = max(total_presses - total_from_timeline, 0)
        press_share_rows.append(
            {
                "session_label": session["session_label"],
                "light on": presses_light_on,
                "light off": presses_light_off,
                "unclassified": unclassified,
                "total_presses": total_presses,
            }
        )

    press_share_df = pd.DataFrame(press_share_rows).set_index("session_label")
    count_cols = ["light on", "light off", "unclassified"]
    share_df = press_share_df[count_cols].div(
        press_share_df["total_presses"].replace(0, np.nan), axis=0
    ).fillna(0)

    fig, ax = new_fig((12, 6))
    share_df.plot(kind="bar", stacked=True, ax=ax, color=["#2ca02c", "#9467bd", "#bdbdbd"])
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Session")
    ax.set_ylabel("Share of all presses")
    ax.set_title("Step 3: presses during light on/off states")
    ax.tick_params(axis="x", rotation=35)
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")

    for x, total in enumerate(press_share_df["total_presses"]):
        ax.text(x, 1.02, f"n={int(total)}", ha="center", va="bottom", fontsize=10)

    fig.tight_layout()
    show_fig(fig)
