#!/usr/bin/env python3
"""
Self-contained analysis script: plot INQNET GUI database data vs sweep voltage.

Workflow:
1) Edit CONFIG block below for the dataset you’re analyzing.
2) Run this file.
3) Output:
   - A plot (optionally saved)
   - An aggregated CSV (optional) that can be archived alongside the log file

Notes:
- Uses sweep log produced by sweep_interferometer_voltage_api.py (logfiles/*.log).
- Uses SQLAlchemy + pandas read_sql (same pattern as your working MWE).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sqlalchemy import create_engine, text


# ============================================================
# CONFIG — EDIT THIS BLOCK PER DATASET (acts like a logbook)
# ============================================================

# 1) Which sweep log file to use
LOG_PATH = "../interferometer control/logfiles/20260205161639.log"  # <-- change me

# 2) Which database table contains the data you want to plot
# Example from your MWE: "TAB117_12_2025_10_10_48"
TABLE = "TAB105_02_2026_16_16_18"        # <-- change me
TABLE = "TAB205_02_2026_16_16_18"

# 3) Database connection (defaults match your MWE)
HOST = "127.0.0.1"
USER = "root"
PASSWORD = "newpassword"
DB = "INQNET_GUI"

# 4) Which columns to plot
# If None: plots all columns starting with "ch".
# Or explicitly list e.g. ["ch0", "ch1", "ch2"]
PLOT_COLS: Optional[List[str]] = None
PLOT_COLS = ['ch0']

# 5) How to aggregate multiple DB samples that fall into the same voltage bin
# "mean" is typical; "sum" can be useful for counts.
AGG_MODE = "mean"  # "mean" or "sum"

# 6) Optional outputs (recommended for archival)
SAVE_PLOT_PNG = True
PLOT_PNG_PATH = "./plot_FQNET_VIS_20260205_timebin_outputs/analysis_plot_vs_voltage.png"

SAVE_AGG_CSV = True
AGG_CSV_PATH = "./plot_FQNET_VIS_20260205_timebin_outputs/analysis_aggregated_vs_voltage.csv"

# 7) Optional trimming of the time window (seconds)
# Positive values shift forward in time, negative shift backward.
#
# Example:
#   END_TIME_SHIFT_S = -2.0
#   → end_timestamp_used = log_end_timestamp - 2 seconds
#
# Set to 0.0 for no trimming.
START_TIME_SHIFT_S = 0.0
END_TIME_SHIFT_S   = 0.0


# ============================================================
# END CONFIG
# ============================================================


# ----------------------------
# Log parsing / sweep schedule
# ----------------------------

@dataclass(frozen=True)
class SweepLog:
    channel: str
    start_timestamp: datetime
    end_timestamp: datetime
    v_start: float
    v_stop: float
    v_step: float
    hold_s: float


def _parse_db_ts(s: str) -> datetime:
    # Log stores 'YYYY-mm-dd HH:MM:SS'
    return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S")
    #return np.datetime64(s)


def read_sweep_log(path: str) -> SweepLog:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Log file not found: {path}")

    kv: Dict[str, str] = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or ":" not in line:
                continue
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip()

    required = [
        "channel",
        "start_timestamp",
        "end_timestamp",
        "start_voltage_V",
        "stop_voltage_V",
        "step_voltage_V",
        "hold_time_s",
    ]
    missing = [k for k in required if k not in kv]
    if missing:
        raise ValueError(f"Log file missing fields: {missing}. Found keys: {sorted(kv.keys())}")

    sweep = SweepLog(
        channel=kv["channel"],
        start_timestamp=_parse_db_ts(kv["start_timestamp"]),
        end_timestamp=_parse_db_ts(kv["end_timestamp"]),
        v_start=float(kv["start_voltage_V"]),
        v_stop=float(kv["stop_voltage_V"]),
        v_step=float(kv["step_voltage_V"]),
        hold_s=float(kv["hold_time_s"]),
    )

    if sweep.hold_s <= 0:
        raise ValueError(f"hold_time_s must be > 0. Got {sweep.hold_s}")
    if sweep.v_step == 0:
        raise ValueError("step_voltage_V cannot be 0.")
    if sweep.end_timestamp <= sweep.start_timestamp:
        raise ValueError(
            f"end_timestamp must be after start_timestamp. Got {sweep.start_timestamp} -> {sweep.end_timestamp}"
        )

    return sweep


def validate_integer_multiple(v_start: float, v_stop: float, v_step: float) -> int:
    """
    Enforce (stop-start)/step is an integer, returning number_of_steps (>=0).
    """
    if v_stop == v_start:
        return 0

    direction = 1.0 if v_stop > v_start else -1.0
    step = abs(v_step) * direction
    span = v_stop - v_start
    n = span / step
    n_round = round(n)

    if not np.isfinite(n):
        raise ValueError("Invalid sweep parameters (non-finite).")
    if abs(n - n_round) > 1e-9:
        raise ValueError(
            "Invalid sweep: (stop - start) must be an integer multiple of step.\n"
            f"Given start={v_start}, stop={v_stop}, step={v_step} => (stop-start)/step = {n} (not integer)."
        )

    n_steps = int(n_round)
    if n_steps < 0:
        raise ValueError("Computed negative number of steps; check parameter signs.")
    return n_steps


def make_voltage_schedule(v_start: float, v_stop: float, v_step: float) -> List[float]:
    """
    Inclusive schedule: [v_start, v_start+step, ..., v_stop]
    """
    n_steps = validate_integer_multiple(v_start, v_stop, v_step)
    if n_steps == 0:
        return [float(np.round(v_start, 6))]

    direction = 1.0 if v_stop > v_start else -1.0
    step = abs(v_step) * direction
    return [float(np.round(v_start + k * step, 6)) for k in range(n_steps + 1)]


def voltage_for_timestamp(
    t: datetime,
    sweep_start: datetime,
    hold_s: float,
    schedule: List[float],
) -> float:
    """
    Map a timestamp to the voltage applied during the hold interval containing it.

    Assumes your sweep program logs:
      start_timestamp = (moment of first transition start->start+step) - hold_s

    So:
      [start_ts, start_ts+hold)          -> schedule[0] (start voltage)
      [start_ts+hold, start_ts+2*hold)   -> schedule[1]
      ...
    """
    dt = (t - sweep_start).total_seconds()
    if dt < 0:
        return schedule[0]
    idx = int(dt // hold_s)
    if idx < 0:
        idx = 0
    if idx >= len(schedule):
        idx = len(schedule) - 1
    return schedule[idx]


# ----------------------------
# Database querying (SQLAlchemy)
# ----------------------------

def fetch_dataframe_between(engine, table: str, start_ts: datetime, end_ts: datetime) -> pd.DataFrame:
    """
    Fetch rows from `table` where datetime BETWEEN :start AND :end.
    """
    q = text(
        f"SELECT * FROM `{table}` "
        f"WHERE `datetime` BETWEEN :start AND :end "
        f"ORDER BY `datetime` ASC;"
    )

    with engine.connect() as conn:
        df = pd.read_sql(
            q,
            conn,
            params={
                "start": start_ts.strftime("%Y-%m-%d %H:%M:%S"),
                "end": end_ts.strftime("%Y-%m-%d %H:%M:%S"),
            },
        )

    if "datetime" not in df.columns:
        raise ValueError("Query result does not contain a 'datetime' column.")

    print("before conversion, df['datetime'].dtype is",df['datetime'].dtype)
    df["datetime"] = pd.to_datetime(df["datetime"])
    print("after conversion, df['datetime'].dtype is",df['datetime'].dtype)
    return df


# ----------------------------
# Aggregation + plotting
# ----------------------------

def choose_plot_cols(df: pd.DataFrame) -> List[str]:
    if PLOT_COLS is not None:
        missing = [c for c in PLOT_COLS if c not in df.columns]
        if missing:
            raise ValueError(f"PLOT_COLS contains missing columns: {missing}. Available: {list(df.columns)}")
        return list(PLOT_COLS)

    # Default: plot "ch*" columns
    cols = [c for c in df.columns if c.startswith("ch")]
    if cols:
        return cols

    # Fallback: numeric columns except datetime
    cols = [c for c in df.select_dtypes(include=[np.number]).columns if c not in ("datetime",)]
    if not cols:
        raise ValueError("No suitable numeric columns found to plot.")
    return cols


def aggregate_by_voltage(df: pd.DataFrame, sweep: SweepLog, schedule: List[float], value_cols: List[str]) -> pd.DataFrame:
    df = df.copy()

    df["voltage"] = df["datetime"].apply(
        lambda ts: voltage_for_timestamp(ts.to_pydatetime(), sweep.start_timestamp, sweep.hold_s, schedule)
    )

    if AGG_MODE == "mean":
        agg = df.groupby("voltage", as_index=False)[value_cols].mean(numeric_only=True)
    elif AGG_MODE == "sum":
        agg = df.groupby("voltage", as_index=False)[value_cols].sum(numeric_only=True)
    else:
        raise ValueError("AGG_MODE must be 'mean' or 'sum'.")

    # Preserve voltage order
    order = {v: i for i, v in enumerate(schedule)}
    agg["__order"] = agg["voltage"].map(order)
    agg = agg.sort_values("__order").drop(columns="__order").reset_index(drop=True)
    return agg

def add_voltage_column(
    df: pd.DataFrame,
    sweep: SweepLog,
    schedule: List[float],
    start_ts_for_mapping: Optional[datetime] = None,
) -> pd.DataFrame:
    """
    Return a copy of df with a new column 'voltage' computed from timestamp->voltage mapping.

    Parameters
    ----------
    df : pd.DataFrame
        Must include a 'datetime' column (datetime64).
    sweep : SweepLog
        Sweep parameters (hold time, etc.).
    schedule : list[float]
        Voltage schedule: [Vstart, Vstart+step, ..., Vstop]
    start_ts_for_mapping : datetime or None
        If None, uses sweep.start_timestamp (recommended).
        If you trimmed the DB window, you usually STILL want to map using sweep.start_timestamp
        (i.e., the physical sweep reference), not the trimmed start.

    Notes
    -----
    This uses the same voltage_for_timestamp() logic you already have.
    """
    if "datetime" not in df.columns:
        raise ValueError("DataFrame must contain a 'datetime' column.")

    df2 = df.copy()
    ref = start_ts_for_mapping if start_ts_for_mapping is not None else sweep.start_timestamp

    df2["voltage"] = df2["datetime"].apply(
        lambda ts: voltage_for_timestamp(ts.to_pydatetime(), ref, sweep.hold_s, schedule)
    )
    return df2



def plot_vs_voltage(agg: pd.DataFrame, value_cols: List[str], title: str):
    x = agg["voltage"].to_numpy()

    plt.figure()
    for c in value_cols:
        y = agg[c].to_numpy()
        plt.plot(x, y, marker="o", linestyle="-", label=c)

    plt.xlabel("Voltage (V)")
    plt.ylabel("Database value (aggregated)")
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.legend()

    if SAVE_PLOT_PNG:
        plt.savefig(PLOT_PNG_PATH, dpi=200, bbox_inches="tight")
        print(f"Saved plot PNG: {PLOT_PNG_PATH}")

    plt.show()

# def plot_vs_seconds(this_df: pd.DataFrame, value_cols: List[str], title: str, start_ts: datetime):
#     x_datetime_seconds = this_df["datetime"].astype("int64")/1e9
#     print("this_df['datetime'] type is",this_df["datetime"].dtype)
#     print("start_ts datatype is",type(start_ts))
#     print("start_ts.tzinfo is",start_ts.tzinfo)
#     print("this_df['datetime'][0] is",this_df["datetime"][0])
#     print("start_ts is",start_ts)
#     print("x_datetime_seconds[0] is",x_datetime_seconds[0])
#     print("start_ts.timestamp() is",start_ts.timestamp())
#     x = x_datetime_seconds - start_ts.timestamp()
#     #print(x[1:10])
#     for c in value_cols:
#         y = this_df[c].to_numpy()
#         plt.plot(x,y,marker='o',linestyle='-',label=c)
#     plt.xlabel('Seconds (s)')
#     plt.ylabel('Counts')
#     plt.title(title)
#     plt.grid(True,alpha=0.3)
#     plt.legend()

#     plt.show()

def plot_vs_seconds(
    df: pd.DataFrame,
    start_ts: datetime,
    value_cols: List[str],
    title: str = "Counts vs seconds since sweep start",
    save_path: Optional[str] = None,
):
    """
    Plot raw database values vs seconds since start_ts.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain a 'datetime' column and the columns in value_cols.
    start_ts : datetime
        Reference time; x-axis is (df['datetime'] - start_ts) in seconds.
    value_cols : list[str]
        Columns to plot (e.g. ['ch0'] or ['ch0','ch1']).
    title : str
        Plot title.
    save_path : str or None
        If not None, save PNG to this path.
    """

    if "datetime" not in df.columns:
        raise ValueError("DataFrame must contain a 'datetime' column.")

    for c in value_cols:
        if c not in df.columns:
            raise ValueError(f"Column '{c}' not found in DataFrame.")

    # Compute seconds since start_ts
    t0 = start_ts
    seconds = (df["datetime"] - t0).dt.total_seconds()

    plt.figure()
    for c in value_cols:
        y = df[c].to_numpy()
        plt.plot(seconds, y, marker=".", linestyle="none", label=c)

    plt.xlabel("Seconds since sweep start")
    plt.ylabel("Counts (raw)")
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.legend()

    if save_path is not None:
        plt.savefig(save_path, dpi=200, bbox_inches="tight")
        print(f"Saved plot: {save_path}")

    plt.show()

def plot_vs_voltage_raw(
    df: pd.DataFrame,
    sweep: SweepLog,
    schedule: List[float],
    value_cols: List[str],
    title: str,
    save_path: Optional[str] = None,
    alpha: float = 0.6,
):
    """
    Plot raw database values vs voltage (no aggregation).
    Multiple points may share the same voltage; all are plotted.

    Parameters
    ----------
    df : pd.DataFrame
        Must have 'datetime' plus the columns in value_cols.
    sweep : SweepLog
        Used for hold time and timestamp->voltage mapping.
    schedule : list[float]
        Voltage schedule: [Vstart, ..., Vstop]
    value_cols : list[str]
        DB columns to plot (e.g. ['ch0'] or ['ch0','ch1'])
    title : str
        Plot title.
    save_path : str or None
        If provided, save PNG here.
    alpha : float
        Transparency for scatter points (useful if many points overlap).
    """
    for c in value_cols:
        if c not in df.columns:
            raise ValueError(f"Column '{c}' not found in DataFrame.")

    dfv = add_voltage_column(df, sweep, schedule)

    x = dfv["voltage"].to_numpy()

    plt.figure()
    for c in value_cols:
        y = dfv[c].to_numpy()
        plt.plot(x, y, marker=".", linestyle="none", label=c, alpha=alpha)

    plt.xlabel("Voltage (V)")
    plt.ylabel("Counts (raw)")
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.legend()

    if save_path is not None:
        plt.savefig(save_path, dpi=200, bbox_inches="tight")
        print(f"Saved plot: {save_path}")

    plt.show()






# ----------------------------
# Main
# ----------------------------

def main():
    sweep = read_sweep_log(LOG_PATH)
    schedule = make_voltage_schedule(sweep.v_start, sweep.v_stop, sweep.v_step)

    # Apply trimming offsets
    start_ts_used = sweep.start_timestamp + timedelta(seconds=START_TIME_SHIFT_S)
    end_ts_used   = sweep.end_timestamp   + timedelta(seconds=END_TIME_SHIFT_S)

    if end_ts_used <= start_ts_used:
        raise ValueError(
            "Trimmed time window is invalid:\n"
            f"start = {start_ts_used}, end = {end_ts_used}"
        )

    print("---- CONFIG ----")
    print(f"LOG_PATH = {LOG_PATH}")
    print(f"TABLE    = {TABLE}")
    print(f"DB       = mysql+pymysql://{USER}:***@{HOST}/{DB}")
    print(f"AGG_MODE = {AGG_MODE}")
    print(f"PLOT_COLS= {PLOT_COLS if PLOT_COLS is not None else '(default: ch*)'}")
    print("---- SWEEP LOG ----")
    print(f"channel: {sweep.channel}")
    print(f"log start_timestamp: {sweep.start_timestamp}")
    print(f"log end_timestamp:   {sweep.end_timestamp}")
    print("---- TIME WINDOW USED ----")
    print(f"START_TIME_SHIFT_S = {START_TIME_SHIFT_S}")
    print(f"END_TIME_SHIFT_S   = {END_TIME_SHIFT_S}")
    print(f"query start = {start_ts_used}")
    print(f"query end   = {end_ts_used}")

    print("------------------")

    engine = create_engine(f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}/{DB}")

    df = fetch_dataframe_between(engine, TABLE, start_ts_used, end_ts_used)
    if df.empty:
        raise RuntimeError("No rows returned from DB query for the given time window.")

    value_cols = choose_plot_cols(df)
    agg = aggregate_by_voltage(df, sweep, schedule, value_cols)

    if SAVE_AGG_CSV:
        agg.to_csv(AGG_CSV_PATH, index=False)
        print(f"Saved aggregated CSV: {AGG_CSV_PATH}")
    
    print("----- METRICS ------")
    print(f"Max counts: {max(df['ch0'])}")
    print(f"Min counts: {min(df['ch0'])}")

    title = (
        f"{sweep.channel} | {TABLE}\n"
        f"{start_ts_used.strftime('%Y-%m-%d %H:%M:%S')} → {end_ts_used.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"V: {sweep.v_start}→{sweep.v_stop} step {sweep.v_step}, hold {sweep.hold_s}s | mode={AGG_MODE}"
    )
    #plot_vs_voltage(agg, value_cols, title)

    plot_vs_voltage_raw(df,sweep,schedule,value_cols,title)

    plot_vs_seconds(df, start_ts_used, value_cols, title)


if __name__ == "__main__":
    main()
