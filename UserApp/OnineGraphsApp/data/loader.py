import re
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from config import EXCLUDED_RATS, MIN_SESSION_DURATION_MIN, S3_BUCKET_NAME, STEP_PREFIXES
from data.s3_storage import S3ConfigError, list_json_index, load_json, s3_configured

_FILENAME_DT_RE = re.compile(r"_(\d{8})_(\d{6})")
_MSK_SUFFIX_RE = re.compile(r"\s*MSK\s*$", re.IGNORECASE)
_MSK_DT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")


def _parse_dt_from_filename(filename: str) -> datetime | None:
    match = _FILENAME_DT_RE.search(filename)
    if not match:
        return None
    return datetime.strptime(match.group(1) + match.group(2), "%Y%m%d%H%M%S")


def _parse_msk_datetime(value: object) -> datetime | None:
    if not value:
        return None
    text = _MSK_SUFFIX_RE.sub("", str(value).strip())
    for fmt in _MSK_DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _resolve_duration_minutes(data: dict) -> float:
    """Use actual start/end duration when available, fallback to planned duration."""
    start = _parse_msk_datetime(data.get("start_time"))
    end = _parse_msk_datetime(data.get("end_time"))
    if start and end and end >= start:
        elapsed = (end - start).total_seconds() / 60.0
        if elapsed > 0:
            return elapsed

    planned = data.get("experiment_duration_minutes")
    try:
        return float(planned)
    except (TypeError, ValueError):
        return np.nan


def _normalize_rat(value: str) -> str:
    return str(value or "").strip().upper()


def _is_excluded_rat(rat: str) -> bool:
    return _normalize_rat(rat) in EXCLUDED_RATS


def _is_excluded_session(rat: str, folder: str) -> bool:
    return _is_excluded_rat(rat) or _is_excluded_rat(folder)


def _is_short_session(duration_min: float) -> bool:
    if duration_min is None or (isinstance(duration_min, float) and np.isnan(duration_min)):
        return True
    return float(duration_min) < MIN_SESSION_DURATION_MIN


def _session_row(meta: dict, data: dict) -> dict:
    left_app = data.get("left_pedal_approaches", 0) or 0
    right_app = data.get("right_pedal_approaches", 0) or 0
    left_press = data.get("left_pedal_presses", 0) or 0
    right_press = data.get("right_pedal_presses", 0) or 0
    duration = _resolve_duration_minutes(data)
    triggers = int(data.get("feeder_triggers", 0) or 0)
    pedal_total = left_app + right_app
    presses_total = left_press + right_press

    dt = _parse_dt_from_filename(meta["file"])
    rat_json = _normalize_rat(data.get("rat_number", ""))
    rat_folder = _normalize_rat(meta["rat"])
    rat = rat_json or rat_folder

    return {
        "s3_key": meta["s3_key"],
        "source_prefix": meta["source_prefix"],
        "file": meta["file"],
        "folder": rat_folder,
        "rat": rat,
        "researcher_name": data.get("researcher_name", ""),
        "dt": dt,
        "duration_min": duration,
        "feeder_triggers": triggers,
        "feeder_approaches": int(data.get("feeder_approaches", 0) or 0),
        "left_pedal_approaches": left_app,
        "right_pedal_approaches": right_app,
        "pedal_approaches_total": pedal_total,
        "left_pedal_presses": left_press,
        "right_pedal_presses": right_press,
        "total_presses": presses_total,
        "triggers_per_min": triggers / duration if duration and duration > 0 else np.nan,
        "trigger_per_pedal_approach": triggers / pedal_total if pedal_total else np.nan,
        "press_per_pedal_approach": presses_total / pedal_total if pedal_total else np.nan,
        "raw": data,
    }


@st.cache_data(ttl=300, show_spinner="Loading file index from S3…")
def _cached_index(step: int) -> list[dict]:
    return list_json_index(step)


@st.cache_data(ttl=300, show_spinner="Loading sessions from S3…")
def _cached_sessions(step: int, exclude_kamilya: bool, min_duration_min: float) -> pd.DataFrame:
    rows = []
    for meta in _cached_index(step):
        if _is_excluded_rat(meta["rat"]):
            continue
        if exclude_kamilya and meta["file"].startswith("Kamilya_"):
            continue
        data = load_json(meta["s3_key"], step)
        row = _session_row(meta, data)
        if _is_excluded_session(row["rat"], row["folder"]):
            continue
        if row["duration_min"] < min_duration_min:
            continue
        rows.append(row)

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).sort_values("dt").reset_index(drop=True)


def _load_sessions(step: int, exclude_kamilya: bool) -> pd.DataFrame:
    return _cached_sessions(step, exclude_kamilya, MIN_SESSION_DURATION_MIN)


def step_data_available(step: int) -> bool:
    if not s3_configured():
        return False
    try:
        return any(
            not _is_excluded_rat(m["rat"])
            for m in _cached_index(step)
        )
    except S3ConfigError:
        return False


def step_dir_exists(step: int) -> bool:
    return step in STEP_PREFIXES and step_data_available(step)


def list_rats(step: int) -> list[str]:
    if not s3_configured():
        return []
    try:
        df = _load_sessions(step, exclude_kamilya=True)
        if df.empty:
            return []
        return sorted(df["rat"].unique())
    except S3ConfigError:
        return []


def load_rat_sessions(step: int, rat: str, include_kamilya: bool = True) -> pd.DataFrame:
    rat_norm = _normalize_rat(rat)
    df = _load_sessions(step, exclude_kamilya=not include_kamilya)
    if df.empty:
        return df
    return df[df["rat"] == rat_norm].reset_index(drop=True)


def load_all_sessions(step: int, exclude_kamilya: bool = True) -> pd.DataFrame:
    return _load_sessions(step, exclude_kamilya=exclude_kamilya)


def load_sessions_all_steps(exclude_kamilya: bool = True) -> pd.DataFrame:
    """All sessions for steps 1-4, with a `step` column."""
    parts = []
    for step in STEP_PREFIXES:
        df = load_all_sessions(step, exclude_kamilya=exclude_kamilya)
        if df.empty:
            continue
        part = df.copy()
        part["step"] = step
        parts.append(part)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True).sort_values("dt").reset_index(drop=True)


def step_source_label(step: int) -> str:
    prefixes = ", ".join(STEP_PREFIXES.get(step, []))
    return f"s3://{S3_BUCKET_NAME}/{{{prefixes}}}"
