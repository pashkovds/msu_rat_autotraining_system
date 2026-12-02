from __future__ import annotations

from datetime import date

import pandas as pd

MONTHS_EN = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def format_date_en(value: date) -> str:
    return f"{MONTHS_EN[value.month - 1]} {value.day}, {value.year}"


def _session_column_label(index: int) -> str:
    return f"Session {index}"


def _build_table_for_date(df: pd.DataFrame, target_date: date) -> pd.DataFrame:
    day_df = df[df["session_date"] == target_date].sort_values(["step", "rat", "dt"])

    rows: list[dict] = []
    max_sessions = 0

    for (rat, step), group in day_df.groupby(["rat", "step"], sort=True):
        group = group.sort_values("dt")
        row: dict = {"Rat": rat, "Step": int(step)}
        for idx, (_, sess) in enumerate(group.iterrows(), start=1):
            row[_session_column_label(idx)] = int(sess["feeder_triggers"])
        max_sessions = max(max_sessions, len(group))
        rows.append(row)

    if not rows:
        return pd.DataFrame()

    columns = ["Rat", "Step"] + [_session_column_label(i) for i in range(1, max_sessions + 1)]
    table = pd.DataFrame(rows).reindex(columns=columns)
    return table.sort_values(["Step", "Rat"]).reset_index(drop=True)


def build_last_day_table(sessions: pd.DataFrame) -> tuple[date | None, pd.DataFrame, bool]:
    """Build table for today or fallback to latest day with sessions.

    Returns (date, table, is_today).
    """
    if sessions.empty or "step" not in sessions.columns:
        return None, pd.DataFrame(), False

    df = sessions.dropna(subset=["dt"]).copy()
    if df.empty:
        return None, pd.DataFrame(), False

    df["session_date"] = pd.to_datetime(df["dt"]).dt.date
    today = date.today()

    table = _build_table_for_date(df, today)
    if not table.empty:
        return today, table, True

    last_day = df["session_date"].max()
    if last_day is None or pd.isna(last_day):
        return None, pd.DataFrame(), False

    table = _build_table_for_date(df, last_day)
    if table.empty:
        return None, pd.DataFrame(), False

    return last_day, table, False
