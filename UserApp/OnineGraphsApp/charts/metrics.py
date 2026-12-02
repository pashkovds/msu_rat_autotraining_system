from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

MIN_DURATION_MIN = 12.0
MIN_TRIGGERS_WEAK = 3
RELIABLE_DURATION_MIN = 15.0
RELIABLE_MIN_TRIGGERS = 5
ROLLING_WINDOW_MIN = 5
N_PROGRESS_BINS = 30
ROLLING_BINS = 9


def enrich_sessions(df: pd.DataFrame, step: int) -> pd.DataFrame:
    if df.empty:
        return df

    out = df.copy()
    out["dt"] = pd.to_datetime(out["dt"])
    out["session_dt_label"] = out["dt"].dt.strftime("%Y-%m-%d %H:%M:%S")

    out["feeder_approach_per_trigger"] = (
        out["feeder_approaches"] / out["feeder_triggers"].replace(0, np.nan)
    )
    out["favorite_pedal_index"] = (
        (out["right_pedal_approaches"] - out["left_pedal_approaches"])
        / out["pedal_approaches_total"].replace(0, np.nan)
    )

    timeline_flags = []
    n_pedal_tl = []
    n_feeder_tl = []
    n_chains = []
    for raw in out["raw"]:
        has_tl = int(
            isinstance(raw.get("pedal_feeder_chains"), list)
            and isinstance(raw.get("action_timeline"), list)
            and bool(raw.get("action_timeline"))
        )
        timeline_flags.append(has_tl)
        pedal_entries = raw.get("pedal_zone_entries", []) or []
        feeder_entries = raw.get("feeder_zone_entries", []) or []
        chains = raw.get("pedal_feeder_chains", []) or []
        n_pedal_tl.append(len(pedal_entries) if isinstance(pedal_entries, list) else 0)
        n_feeder_tl.append(len(feeder_entries) if isinstance(feeder_entries, list) else 0)
        n_chains.append(len(chains) if isinstance(chains, list) else int(chains or 0))

    out["has_timeline"] = timeline_flags
    out["n_pedal_tl"] = n_pedal_tl
    out["n_feeder_entries_timeline"] = n_feeder_tl
    out["n_chains"] = n_chains

    if step >= 2:
        out["presses_per_min"] = out["total_presses"] / out["duration_min"].replace(0, np.nan)
        out["reward_per_press"] = out["feeder_triggers"] / out["total_presses"].replace(0, np.nan)
        out["session_efficiency"] = (
            out["total_presses"] / out["pedal_approaches_total"].replace(0, np.nan)
        )
        out = out.sort_values("dt").reset_index(drop=True)
        out["training_minutes_cum"] = out["duration_min"].cumsum()
        out["rewards_cum"] = out["feeder_triggers"].cumsum()

    out["session_idx"] = np.arange(len(out))
    return out


def enrich_comparison(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    out = enrich_sessions(df, step=1)
    out["trigger_per_pedal"] = out["trigger_per_pedal_approach"]
    out["pedal_entries_per_reward"] = np.where(
        (out["has_timeline"] == 1) & (out["feeder_triggers"] > 0),
        out["n_pedal_tl"] / out["feeder_triggers"],
        np.nan,
    )
    out["low_reliability"] = (out["duration_min"] < MIN_DURATION_MIN) | (
        out["feeder_triggers"] < MIN_TRIGGERS_WEAK
    )
    out["reliable"] = (out["duration_min"] >= RELIABLE_DURATION_MIN) & (
        out["feeder_triggers"] >= RELIABLE_MIN_TRIGGERS
    )
    return out


def build_timeline_tables(sessions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    timeline = sessions[sessions["has_timeline"] == 1]
    all_events: list[dict] = []
    all_chains: list[dict] = []

    for _, row in timeline.iterrows():
        d = row["raw"]
        label = row["session_dt_label"]

        for ev in d.get("pedal_zone_entries", []) or []:
            all_events.append(
                {
                    "file": row["file"],
                    "session_label": label,
                    "t_rel_seconds": ev.get("t_rel_seconds", np.nan),
                    "event_type": "pedal_zone_enter",
                    "side": ev.get("side"),
                }
            )
        for ev in d.get("feeder_zone_entries", []) or []:
            all_events.append(
                {
                    "file": row["file"],
                    "session_label": label,
                    "t_rel_seconds": ev.get("t_rel_seconds", np.nan),
                    "event_type": "feeder_zone_enter",
                    "side": "feeder",
                }
            )
        for ev in d.get("feeder_command_events", []) or []:
            all_events.append(
                {
                    "file": row["file"],
                    "session_label": label,
                    "t_rel_seconds": ev.get("t_rel_seconds", np.nan),
                    "event_type": "feeder_command_sent",
                    "side": ev.get("from_side"),
                }
            )
        for ch in d.get("pedal_feeder_chains", []) or []:
            ch2 = dict(ch)
            ch2["file"] = row["file"]
            ch2["session_label"] = label
            all_chains.append(ch2)

    events_df = pd.DataFrame(all_events)
    chains_df = pd.DataFrame(all_chains)
    if not events_df.empty:
        events_df = events_df.sort_values(["session_label", "t_rel_seconds"]).reset_index(drop=True)
    if not chains_df.empty:
        chains_df = chains_df.sort_values(["session_label", "chain_index"]).reset_index(drop=True)
    return events_df, chains_df


def _seconds_from_text(text: Any) -> float:
    if not isinstance(text, str):
        return np.nan
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:sec|\u0441\u0435\u043a)", text)
    return float(match.group(1)) if match else np.nan


def _side_from_text(text: Any) -> str:
    text = str(text).lower()
    if "left pedal" in text or "\u043b\u0435\u0432\u043e\u0439 \u043f\u0435\u0434\u0430\u043b" in text or "\u043b\u0435\u0432\u0430\u044f \u043f\u0435\u0434\u0430\u043b" in text:
        return "left"
    if "right pedal" in text or "\u043f\u0440\u0430\u0432\u043e\u0439 \u043f\u0435\u0434\u0430\u043b" in text or "\u043f\u0440\u0430\u0432\u0430\u044f \u043f\u0435\u0434\u0430\u043b" in text:
        return "right"
    return np.nan


def _event_name(ev: dict) -> str:
    event = ev.get("event")
    text = str(ev.get("text", "")).lower()
    if event:
        return event
    if (
        "approached left pedal" in text
        or "approached right pedal" in text
        or "\u043f\u043e\u0434\u043e\u0448\u043b\u0430 \u043a \u043b\u0435\u0432\u043e\u0439 \u043f\u0435\u0434\u0430\u043b\u0438" in text
        or "\u043f\u043e\u0434\u043e\u0448\u043b\u0430 \u043a \u043f\u0440\u0430\u0432\u043e\u0439 \u043f\u0435\u0434\u0430\u043b\u0438" in text
    ):
        return "pedal_zone_enter"
    return "other"


def _event_time(ev: dict) -> float:
    try:
        return float(ev.get("t_rel_seconds"))
    except (TypeError, ValueError):
        return np.nan


def _first_between(events, start, end, predicate):
    for ev in events:
        t = ev["_t"]
        if start <= t < end and predicate(ev):
            return ev
    return None


def _count_between(events, start, end, predicate):
    return sum(1 for ev in events if start <= ev["_t"] < end and predicate(ev))


def build_step3_tables(sessions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    sessions = sessions.copy()
    sessions["dt"] = pd.to_datetime(sessions["dt"])
    if "session_dt_label" not in sessions.columns:
        sessions["session_dt_label"] = sessions["dt"].dt.strftime("%Y-%m-%d %H:%M:%S")

    session_rows: list[dict] = []
    trial_rows: list[dict] = []

    for _, row in sessions.iterrows():
        d = row["raw"]
        session_label = row["session_dt_label"][:16] if row["session_dt_label"] else row["file"]
        light_range = d.get("light_on_window_sec_range", [np.nan, np.nan])
        wait_range = d.get("reward_wait_sec_range", [np.nan, np.nan])

        events = []
        for ev in d.get("action_timeline", []) or []:
            t = _event_time(ev)
            if not np.isfinite(t):
                continue
            ev2 = dict(ev)
            ev2["_t"] = t
            ev2["_event"] = _event_name(ev)
            ev2["_side"] = _side_from_text(ev.get("text", ""))
            events.append(ev2)
        events = sorted(events, key=lambda ev: ev["_t"])

        light_events = [ev for ev in events if ev["_event"] == "pedal_light_on"]
        for trial_idx, light_ev in enumerate(light_events, start=1):
            start = light_ev["_t"]
            next_start = light_events[trial_idx]["_t"] if trial_idx < len(light_events) else np.inf

            window_ev = _first_between(
                events,
                start,
                min(start + 1.0, next_start),
                lambda ev: ev["_event"] == "pedal_light_window_interval",
            )
            window_sec = (
                _seconds_from_text(window_ev.get("text", ""))
                if window_ev
                else _seconds_from_text(light_ev.get("text", ""))
            )
            nominal_window_end = start + window_sec if np.isfinite(window_sec) else next_start
            search_end = min(nominal_window_end, next_start)

            sound_ev = None
            for ev in reversed(events):
                if ev["_t"] < start - 5:
                    break
                if ev["_t"] <= start and ev["_event"] == "sound":
                    sound_ev = ev
                    break

            timeout_ev = _first_between(
                events, start, next_start, lambda ev: ev["_event"] == "pedal_light_window_timeout_no_feed"
            )
            feed_ev = _first_between(
                events, start, next_start, lambda ev: ev["_event"] == "feeder_command_sent"
            )
            off_ev = _first_between(events, start, next_start, lambda ev: ev["_event"] == "pedal_light_off")
            wait_ev = _first_between(
                events, start, next_start, lambda ev: ev["_event"] == "pedal_light_wait_interval"
            )

            if feed_ev is not None:
                press_ev = _first_between(
                    events,
                    start,
                    feed_ev["_t"] + 0.5,
                    lambda ev: ev["_event"] == "pedal_press_detected",
                )
                response_end = feed_ev["_t"]
            else:
                press_ev = _first_between(
                    events, start, search_end, lambda ev: ev["_event"] == "pedal_press_detected"
                )
                response_end = search_end

            first_pedal_approach = _first_between(
                events, start, response_end, lambda ev: ev["_event"] == "pedal_zone_enter"
            )
            ignored_presses = _count_between(
                events,
                start,
                next_start,
                lambda ev: ev["_event"] == "pedal_press_ignored_light_off",
            )

            if feed_ev is not None:
                outcome = "success"
            elif timeout_ev is not None:
                outcome = "timeout"
            elif press_ev is not None:
                outcome = "press_no_feed"
            else:
                outcome = "no_press"

            trial_rows.append(
                {
                    "file": row["file"],
                    "session_label": session_label,
                    "trial_idx": trial_idx,
                    "outcome": outcome,
                    "is_success": outcome == "success",
                    "has_timeout": timeout_ev is not None,
                    "ignored_presses": ignored_presses,
                    "pedal_approach_latency_sec": (
                        first_pedal_approach["_t"] - start if first_pedal_approach else np.nan
                    ),
                }
            )

        n_success = sum(1 for t in trial_rows if t["file"] == row["file"] and t["is_success"])
        session_rows.append(
            {
                "file": row["file"],
                "session_label": session_label,
                "session_dt_label": row["session_dt_label"],
                "feeder_triggers": row["feeder_triggers"],
                "total_presses": row["total_presses"],
                "n_light_windows": len(light_events),
                "n_success": n_success,
                "light_window_min_config": light_range[0] if len(light_range) else np.nan,
                "light_window_max_config": light_range[1] if len(light_range) > 1 else np.nan,
            }
        )

    session_df = pd.DataFrame(session_rows)
    trial_df = pd.DataFrame(trial_rows)
    return session_df, trial_df


def build_minute_rolling_df(sessions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    minute_rows = []
    for _, row in sessions.iterrows():
        d = row["raw"]
        duration_min = float(row["duration_min"])
        if not np.isfinite(duration_min) or duration_min <= 0:
            continue
        events = d.get("feeder_command_events", [])
        timeline = d.get("action_timeline", [])
        if not isinstance(events, list) or not events or not isinstance(timeline, list) or not timeline:
            continue

        n_bins = int(np.ceil(duration_min))
        if n_bins <= 0:
            continue

        valid_t_rel = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            t_rel = ev.get("t_rel_seconds")
            try:
                t_rel = float(t_rel)
            except (TypeError, ValueError):
                continue
            if t_rel >= 0:
                valid_t_rel.append(t_rel)
        if not valid_t_rel:
            continue

        minute_counts = np.zeros(n_bins, dtype=float)
        for t_rel in valid_t_rel:
            minute_idx = int(t_rel // 60)
            if 0 <= minute_idx < n_bins:
                minute_counts[minute_idx] += 1.0

        for minute_idx in range(n_bins):
            minute_rows.append(
                {
                    "rat": row["rat"],
                    "session": row["file"],
                    "minute_from_start": minute_idx,
                    "triggers_per_min": minute_counts[minute_idx],
                }
            )

    minute_df = pd.DataFrame(minute_rows)
    if minute_df.empty:
        return minute_df, minute_df

    per_rat = (
        minute_df.groupby(["rat", "minute_from_start"], as_index=False)["triggers_per_min"]
        .mean()
        .sort_values(["rat", "minute_from_start"])
    )
    per_rat["rolling_tpm"] = per_rat.groupby("rat")["triggers_per_min"].transform(
        lambda s: s.rolling(ROLLING_WINDOW_MIN, min_periods=1, center=True).mean()
    )
    overall = (
        minute_df.groupby("minute_from_start", as_index=False)["triggers_per_min"]
        .mean()
        .sort_values("minute_from_start")
    )
    overall["rolling_tpm"] = overall["triggers_per_min"].rolling(
        ROLLING_WINDOW_MIN, min_periods=1, center=True
    ).mean()
    return per_rat, overall


def build_progress_rolling_df(sessions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    progress_rows = []
    for _, row in sessions.iterrows():
        d = row["raw"]
        duration_min = float(row["duration_min"])
        if not np.isfinite(duration_min) or duration_min <= 0:
            continue
        duration_sec = duration_min * 60.0
        events = d.get("feeder_command_events", [])
        timeline = d.get("action_timeline", [])
        if not isinstance(events, list) or not events or not isinstance(timeline, list) or not timeline:
            continue

        valid_t_rel = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            try:
                t_rel = float(ev.get("t_rel_seconds"))
            except (TypeError, ValueError):
                continue
            if t_rel >= 0:
                valid_t_rel.append(t_rel)
        if not valid_t_rel:
            continue

        bin_counts = np.zeros(N_PROGRESS_BINS, dtype=float)
        for t_rel in valid_t_rel:
            progress = min(max(t_rel / duration_sec, 0.0), 0.999999)
            bin_idx = int(progress * N_PROGRESS_BINS)
            if 0 <= bin_idx < N_PROGRESS_BINS:
                bin_counts[bin_idx] += 1.0

        bin_minutes = duration_min / N_PROGRESS_BINS
        if bin_minutes <= 0:
            continue
        tpm_bins = bin_counts / bin_minutes

        for bin_idx in range(N_PROGRESS_BINS):
            progress_rows.append(
                {
                    "rat": row["rat"],
                    "progress_bin": bin_idx + 1,
                    "progress_pct": bin_idx / N_PROGRESS_BINS * 100.0,
                    "triggers_per_min": tpm_bins[bin_idx],
                }
            )

    progress_df = pd.DataFrame(progress_rows)
    if progress_df.empty:
        return progress_df, progress_df

    per_rat_prog = (
        progress_df.groupby(["rat", "progress_bin", "progress_pct"], as_index=False)["triggers_per_min"]
        .mean()
        .sort_values(["rat", "progress_bin"])
    )
    per_rat_prog["rolling_tpm"] = per_rat_prog.groupby("rat")["triggers_per_min"].transform(
        lambda s: s.rolling(ROLLING_BINS, min_periods=1, center=True).mean()
    )
    per_rat_prog["rolling_tpm"] = per_rat_prog.groupby("rat")["rolling_tpm"].transform(
        lambda s: s.rolling(ROLLING_BINS, min_periods=1, center=True).mean()
    )

    overall_prog = (
        progress_df.groupby(["progress_bin", "progress_pct"], as_index=False)["triggers_per_min"]
        .mean()
        .sort_values("progress_bin")
    )
    overall_prog["rolling_tpm"] = overall_prog["triggers_per_min"].rolling(
        ROLLING_BINS, min_periods=1, center=True
    ).mean()
    overall_prog["rolling_tpm"] = overall_prog["rolling_tpm"].rolling(
        ROLLING_BINS, min_periods=1, center=True
    ).mean()
    return per_rat_prog, overall_prog
