from __future__ import annotations

import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from charts import captions as cap
from charts.metrics import (
    MIN_DURATION_MIN,
    MIN_TRIGGERS_WEAK,
    RELIABLE_DURATION_MIN,
    RELIABLE_MIN_TRIGGERS,
    build_minute_rolling_df,
    build_progress_rolling_df,
    enrich_comparison,
)
from charts.plot_utils import chart_note, new_fig, show_fig


def render_comparison_section(step: int, sessions: pd.DataFrame) -> None:
    if step != 1:
        return

    st.subheader("Overview Charts")
    st.caption(f"Cross-rat comparison for step {step} (ComparisonRats.ipynb method)")

    if sessions.empty:
        st.warning("No data available for overview charts at this step.")
        return

    sess = enrich_comparison(sessions)
    rats = sorted(sess["rat"].unique())
    st.info(f"**{len(sess)}** sessions across rats: {', '.join(rats)}")

    _plot_duration_vs_rewards(sess)
    _plot_cum_rewards_vs_time(sess)
    _plot_tpm_all(sess)
    _plot_tpm_reliable(sess)
    _plot_median_tpm_reliable(sess)
    _plot_efficiency_violin(sess)
    _plot_median_efficiency(sess)
    _plot_pedal_entries_per_reward(sess)
    _plot_cum_time_vs_rewards_noncum(sess)
    _plot_rolling_minute(sess)
    _plot_rolling_progress(sess)


def _plot_duration_vs_rewards(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_DURATION_VS_REWARDS)
    fig, ax = new_fig((10, 6))
    for rat in sorted(sess["rat"].unique()):
        sub = sess[sess["rat"] == rat]
        ax.scatter(sub["duration_min"], sub["feeder_triggers"], label=rat, alpha=0.75, s=80)
    ax.axvline(MIN_DURATION_MIN, color="gray", linestyle="--", alpha=0.6)
    ax.axhline(MIN_TRIGGERS_WEAK - 1, color="orange", linestyle=":", alpha=0.6)
    ax.set_xlabel("Duration (min)")
    ax.set_ylabel("Feeder triggers")
    ax.set_title("1) Session duration vs rewards (by rat)")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)


def _plot_cum_rewards_vs_time(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_CUM_REWARDS_TIME)
    fig, ax = new_fig((10, 6))
    for rat in sorted(sess["rat"].unique()):
        sub = sess[sess["rat"] == rat].sort_values("dt").reset_index(drop=True)
        cum_time_h = sub["duration_min"].cumsum() / 60.0
        cum_trig = sub["feeder_triggers"].cumsum().to_numpy()
        ax.plot(
            np.concatenate([[0.0], cum_time_h]),
            np.concatenate([[0], cum_trig]),
            marker="o",
            markersize=5,
            label=rat,
            alpha=0.9,
        )
    ax.set_xlabel("Cumulative training time (hours)")
    ax.set_ylabel("Cumulative feeder triggers")
    ax.set_title("2) Cumulative rewards vs cumulative time")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)


def _plot_tpm_all(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_TPM_ALL)
    plot_all = sess.copy()
    plot_all["reliability"] = np.where(plot_all["low_reliability"], "low", "ok")
    fig, ax = new_fig((10, 6))
    order = sorted(sess["rat"].unique())
    sns.boxplot(data=plot_all, x="rat", y="triggers_per_min", order=order, ax=ax, color="lightblue")
    sns.stripplot(
        data=plot_all,
        x="rat",
        y="triggers_per_min",
        hue="reliability",
        order=order,
        dodge=True,
        alpha=0.65,
        size=7,
        ax=ax,
    )
    ax.set_title("3) Triggers per minute by session (all sessions)")
    ax.legend(title="reliability", bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)


def _plot_tpm_reliable(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_TPM_RELIABLE)
    rel = sess[sess["reliable"]].copy()
    if rel.empty:
        st.caption("4) No reliable sessions for boxplot (duration>=15, triggers>=5).")
        return
    fig, ax = new_fig((10, 6))
    order = sorted(rel["rat"].unique())
    sns.boxplot(data=rel, x="rat", y="triggers_per_min", order=order, ax=ax, color="lightgreen")
    sns.stripplot(data=rel, x="rat", y="triggers_per_min", order=order, color="black", alpha=0.55, size=8, ax=ax)
    ax.set_title("4) Triggers per minute - reliable sessions only")
    fig.tight_layout()
    show_fig(fig)


def _plot_median_tpm_reliable(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_MEDIAN_TPM)
    rel = sess[sess["reliable"]].copy()
    if rel.empty:
        return
    summary = []
    for rat in sorted(rel["rat"].unique()):
        vals = rel.loc[rel["rat"] == rat, "triggers_per_min"].dropna()
        if vals.empty:
            continue
        summary.append(
            {
                "rat": rat,
                "med": vals.median(),
                "lo": vals.quantile(0.25),
                "hi": vals.quantile(0.75),
            }
        )
    if not summary:
        return
    s = pd.DataFrame(summary)
    fig, ax = new_fig((10, 6))
    x = np.arange(len(s))
    ax.bar(x, s["med"], color="steelblue", edgecolor="black")
    ax.errorbar(x, s["med"], yerr=[s["med"] - s["lo"], s["hi"] - s["med"]], fmt="none", color="black", capsize=6)
    ax.set_xticks(x)
    ax.set_xticklabels(s["rat"])
    ax.set_ylabel("Triggers/min")
    ax.set_title("5) Summary: median reward rate (IQR, reliable sessions)")
    fig.tight_layout()
    show_fig(fig)


def _plot_efficiency_violin(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_EFFICIENCY_VIOLIN)
    eff = sess[(sess["reliable"]) & (sess["pedal_approaches_total"] > 0)].copy()
    if eff.empty:
        return
    fig, ax = new_fig((10, 6))
    order = sorted(eff["rat"].unique())
    sns.violinplot(data=eff, x="rat", y="trigger_per_pedal", order=order, ax=ax, inner=None, color="wheat")
    sns.stripplot(data=eff, x="rat", y="trigger_per_pedal", order=order, color="black", alpha=0.5, size=6, ax=ax)
    ax.set_title("6) Efficiency: triggers per pedal approach")
    ax.set_ylabel("Triggers / pedal approaches")
    fig.tight_layout()
    show_fig(fig)


def _plot_median_efficiency(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_MEDIAN_EFFICIENCY)
    eff = sess[(sess["reliable"]) & (sess["pedal_approaches_total"] > 0)].copy()
    if eff.empty:
        return
    summary = []
    for rat in sorted(eff["rat"].unique()):
        vals = eff.loc[eff["rat"] == rat, "trigger_per_pedal"].dropna()
        if vals.empty:
            continue
        summary.append({"rat": rat, "med": vals.median(), "lo": vals.quantile(0.25), "hi": vals.quantile(0.75)})
    s = pd.DataFrame(summary)
    fig, ax = new_fig((10, 6))
    x = np.arange(len(s))
    ax.bar(x, s["med"], color="darkorange", edgecolor="black")
    ax.errorbar(x, s["med"], yerr=[s["med"] - s["lo"], s["hi"] - s["med"]], fmt="none", color="black", capsize=6)
    ax.set_xticks(x)
    ax.set_xticklabels(s["rat"])
    ax.set_title("7) Chain efficiency summary (median, IQR)")
    fig.tight_layout()
    show_fig(fig)


def _plot_pedal_entries_per_reward(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_PEDAL_PER_REWARD)
    tl = sess[
        (sess["has_timeline"] == 1)
        & (sess["feeder_triggers"] > 0)
        & sess["pedal_entries_per_reward"].notna()
    ].copy()
    if tl.empty:
        st.caption("8) No timeline sessions available for pedal-entry-per-reward chart.")
        return
    fig, ax = new_fig((10, 6))
    order = sorted(tl["rat"].unique())
    sns.boxplot(data=tl, x="rat", y="pedal_entries_per_reward", order=order, ax=ax, color="lightblue")
    sns.stripplot(
        data=tl,
        x="rat",
        y="pedal_entries_per_reward",
        hue="low_reliability",
        order=order,
        dodge=True,
        alpha=0.65,
        size=7,
        ax=ax,
    )
    ax.set_title("8) Timeline: pedal entries per reward")
    fig.tight_layout()
    show_fig(fig)


def _plot_cum_time_vs_rewards_noncum(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_TIME_VS_REWARDS)
    fig, ax = new_fig((10, 6))
    for rat in sorted(sess["rat"].unique()):
        sub = sess[sess["rat"] == rat].sort_values("dt").reset_index(drop=True)
        cum_time_h = sub["duration_min"].cumsum() / 60.0
        triggers = sub["feeder_triggers"].to_numpy()
        ax.plot(np.concatenate([[0.0], cum_time_h]), np.concatenate([[0], triggers]), marker="o", label=rat)
    ax.set_xlabel("Cumulative time (hours)")
    ax.set_ylabel("Feeder triggers per session")
    ax.set_title("9) Cumulative time vs rewards (non-cumulative rewards)")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)


def _plot_rolling_minute(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_ROLLING_MINUTE)
    per_rat, overall = build_minute_rolling_df(sess)
    if per_rat.empty:
        st.caption("10) No data available for minute-level rolling chart.")
        return
    fig, ax = new_fig((11, 6))
    for rat in sorted(per_rat["rat"].unique()):
        sub = per_rat[per_rat["rat"] == rat]
        ax.plot(sub["minute_from_start"], sub["rolling_tpm"], linewidth=2, alpha=0.85, label=f"{rat}")
    ax.plot(
        overall["minute_from_start"],
        overall["rolling_tpm"],
        color="black",
        linewidth=3,
        linestyle="--",
        label="ALL rats",
    )
    ax.set_xlabel("Minute from session start")
    ax.set_ylabel("Mean feeder triggers / min")
    ax.set_title("10) Rolling activity from session start")
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)


def _plot_rolling_progress(sess: pd.DataFrame) -> None:
    chart_note(cap.CMP_ROLLING_PROGRESS)
    per_rat_prog, overall_prog = build_progress_rolling_df(sess)
    if per_rat_prog.empty:
        st.caption("11) No data available for normalized rolling chart.")
        return
    fig, ax = new_fig((11, 6))
    for rat in sorted(per_rat_prog["rat"].unique()):
        sub = per_rat_prog[per_rat_prog["rat"] == rat]
        ax.plot(sub["progress_pct"], sub["rolling_tpm"], linewidth=2, alpha=0.8, label=f"{rat}")
    ax.plot(
        overall_prog["progress_pct"],
        overall_prog["rolling_tpm"],
        color="black",
        linewidth=3,
        linestyle="--",
        label="ALL rats",
    )
    ax.set_xlabel("Session progress (%)")
    ax.set_ylabel("Triggers/min (rolling)")
    ax.set_title("11) Rolling profile by normalized session time")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    show_fig(fig)
