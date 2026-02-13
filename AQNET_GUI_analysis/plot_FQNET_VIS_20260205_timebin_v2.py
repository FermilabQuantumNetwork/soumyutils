#!/usr/bin/env python3
"""
Self-contained analysis script: plot INQNET GUI database data vs sweep voltage.

DROP-IN REPLACEMENT for plot_FQNET_VIS_20260106_timebin.py, modified to:
  - Use the sweep logfile's CSV "datetimestamp,voltage_V" timeline to map DB timestamps -> voltage,
    instead of assuming fixed hold bins / linear sweep timing.

Everything else (config, DB query, plotting, aggregation) is kept the same.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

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
PLOT_COLS = ["ch0"]

# 5) How to aggregate multiple DB samples that fall into the same voltage bin
# "mean" is typical; "sum" can be useful for counts.
AGG_MODE = "sum"  # "mean" or "sum"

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
END_TIME_SHIFT_S = 0.0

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

    # NEW: arrived-at timeline from the log CSV block (sorted by time)
    timeline_ts_ns: np.ndarray  # int64 ns since epoch
    timeline_v: np.ndarray      # float volts


def _parse_db_ts_seconds(s: str) -> datetime:
    # Metadata stores 'YYYY-mm-dd HH:MM:SS'
    return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S")


def _parse_log_csv_ts(s: str) -> datetime:
    """
    CSV rows store timestamps like 'YYYY-mm-dd HH:MM:SS.mmm' (milliseconds).
    Be permissive: accept with or without fractional seconds.
    """
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError(f"Unrecognized CSV datetimestamp format: {s!r}")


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


def _read_voltage_timeline_from_log(
    path: str,
    start_ts: datetime,
    end_ts: datetime,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Parse the CSV block:

      datetimestamp,voltage_V
      2026-...,...   (non-comment lines)

    Returns:
      timeline_ts_ns (int64 ns), timeline_v (float)
    Filter:
      - only rows between [start_ts, end_ts] (inclusive) to exclude ramp-down etc.
    """
    in_csv = False
    ts_list: List[datetime] = []
    v_list: List[float] = []

    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue

            if line.startswith("#"):
                continue

            # Find the CSV header
            if not in_csv:
                if line.lower().replace(" ", "") == "datetimestamp,voltage_v":
                    in_csv = True
                continue

            # CSV row: timestamp,voltage
            parts = [p.strip() for p in line.split(",")]
            if len(parts) != 2:
                # If anything weird appears, just skip it rather than breaking the script.
                continue

            dt = _parse_log_csv_ts(parts[0])
            if dt < start_ts or dt > end_ts:
                continue

            try:
                vv = float(parts[1])
            except ValueError:
                continue

            ts_list.append(dt)
            v_list.append(vv)

    if not ts_list:
        raise ValueError(
            "No voltage timeline rows were parsed from the logfile within the sweep window.\n"
            f"Log: {path}\n"
            f"Window: {start_ts} -> {end_ts}\n"
            "Make sure the logfile contains the CSV block and that start/end timestamps are correct."
        )

    # Sort by time (defensive)
    order = np.argsort(ts_list)
    ts_sorted = [ts_list[i] for i in order]
    v_sorted = [v_list[i] for i in order]

    # Convert to int64 ns since epoch for fast mapping
    ts_ns = pd.to_datetime(ts_sorted).view("int64")
    v_arr = np.asarray(v_sorted, dtype=float)

    # De-duplicate identical timestamps (keep last)
    # (rare, but avoids searchsorted edge weirdness)
    if len(ts_ns) > 1:
        keep = np.ones(len(ts_ns), dtype=bool)
        keep[:-1] = ts_ns[:-1] != ts_ns[1:]
        ts_ns = ts_ns[keep]
        v_arr = v_arr[keep]

    return ts_ns, v_arr


def read_sweep_log(path: str) -> SweepLog:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Log file not found: {path}")

    # Parse "# key: value" metadata
    kv: Dict[str, str] = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("#"):
                continue
            # strip leading "#"
            line2 = line[1:].strip()
            if not line2 or ":" not in line2:
                continue
            k, v = line2.split(":", 1)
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

    start_ts = _parse_db_ts_seconds(kv["start_timestamp"])
    end_ts = _parse_db_ts_seconds(kv["end_timestamp"])

    sweep_tmp = SweepLog(
        channel=kv["channel"],
        start_timestamp=start_ts,
        end_timestamp=end_ts,
        v_start=float(kv["start_voltage_V"]),
        v_stop=float(kv["stop_voltage_V"]),
        v_step=float(kv["step_voltage_V"]),
        hold_s=float(kv["hold_time_s"]),
        timeline_ts_ns=np.array([], dtype=np.int64),
        timeline_v=np.array([], dtype=float),
    )

    if sweep_tmp.hold_s <= 0:
        raise ValueError(f"hold_time_s must be > 0. Got {sweep_tmp.hold_s}")
    if sweep_tmp.v_step == 0:
        raise ValueError("step_voltage_V cannot be 0.")
    if sweep_tmp.end_timestamp <= sweep_tmp.start_timestamp:
        raise ValueError(
            f"end_timestamp must be after start_timestamp. Got {sweep_tmp.start_timestamp} -> {sweep_tmp.end_timestamp}"
        )

    # NEW: parse timeline rows within [start_timestamp, end_timestamp]
    ts_ns, v_arr = _read_voltage_timeline_from_log(path, start_ts, end_ts)

    return SweepLog(
        channel=sweep_tmp.channel,
        start_timestamp=sweep_tmp.start_timestamp,
        end_timestamp=sweep_tmp.end_timestamp,
        v_start=sweep_tmp.v_start,
        v_stop=sweep_tmp.v_stop,
        v_step=sweep_tmp.v_step,
        hold_s=sweep_tmp.hold_s,
        timeline_ts_ns=ts_ns,
        timeline_v=v_arr,
    )


# ----------------------------
# Timeline-based timestamp -> voltage mapping
# ----------------------------

def voltage_for_timestamps_from_timeline(
    ts_ns: np.ndarray,
    timeline_ts_ns: np.ndarray,
    timeline_v: np.ndarray,
) -> np.ndarray:
    """
    Piecewise-constant mapping using "arrived-at" events:

      voltage(t) = voltage at the most recent timeline timestamp <= t

    Behavior:
      - t earlier than first event -> first event's voltage
      - t later than last event    -> last event's voltage
    """
    if timeline_ts_ns.size == 0:
        raise ValueError("Empty voltage timeline (timeline_ts_ns).")

    # idx = index of last timeline timestamp <= t
    # searchsorted(..., side="right") gives insertion point to the right,
    # so subtract 1 to get last <=
    idx = np.searchsorted(timeline_ts_ns, ts_ns, side="right") - 1
    idx = np.clip(idx, 0, len(timeline_ts_ns) - 1)
    return timeline_v[idx]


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

    print("before conversion, df['datetime'].dtype is", df["datetime"].dtype)
    df["datetime"] = pd.to_datetime(df["datetime"])
    print("after conversion, df['datetime'].dtype is", df["datetime"].dtype)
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


def add_voltage_column(
    df: pd.DataFrame,
    sweep: SweepLog,
    schedule: List[float],
    start_ts_for_mapping: Optional[datetime] = None,
) -> pd.DataFrame:
    """
    Return a copy of df with a new column 'voltage' computed from the logfile CSV timeline,
    NOT from hold-time binning.

    Kept the same signature as the previous version so the rest of the script stays unchanged.
    """
    if "datetime" not in df.columns:
        raise ValueError("DataFrame must contain a 'datetime' column.")

    df2 = df.copy()

    # Convert df timestamps to ns for vectorized mapping
    ts_ns = df2["datetime"].view("int64").to_numpy()

    df2["voltage"] = voltage_for_timestamps_from_timeline(
        ts_ns=ts_ns,
        timeline_ts_ns=sweep.timeline_ts_ns,
        timeline_v=sweep.timeline_v,
    )

    return df2


def aggregate_by_voltage(df: pd.DataFrame, sweep: SweepLog, schedule: List[float], value_cols: List[str]) -> pd.DataFrame:
    dfv = add_voltage_column(df, sweep, schedule)

    if AGG_MODE == "mean":
        agg = dfv.groupby("voltage", as_index=False)[value_cols].mean(numeric_only=True)
    elif AGG_MODE == "sum":
        agg = dfv.groupby("voltage", as_index=False)[value_cols].sum(numeric_only=True)
    else:
        raise ValueError("AGG_MODE must be 'mean' or 'sum'.")

    # Preserve voltage order (same behavior as before)
    order = {v: i for i, v in enumerate(schedule)}
    agg["__order"] = agg["voltage"].map(order)
    agg = agg.sort_values("__order").drop(columns="__order").reset_index(drop=True)
    return agg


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


def plot_vs_seconds(
    df: pd.DataFrame,
    start_ts: datetime,
    value_cols: List[str],
    title: str = "Counts vs seconds since sweep start",
    save_path: Optional[str] = None,
):
    """
    Plot raw database values vs seconds since start_ts.
    """
    if "datetime" not in df.columns:
        raise ValueError("DataFrame must contain a 'datetime' column.")

    for c in value_cols:
        if c not in df.columns:
            raise ValueError(f"Column '{c}' not found in DataFrame.")

    seconds = (df["datetime"] - start_ts).dt.total_seconds()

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

    # Apply trimming offsets (unchanged)
    start_ts_used = sweep.start_timestamp + timedelta(seconds=START_TIME_SHIFT_S)
    end_ts_used = sweep.end_timestamp + timedelta(seconds=END_TIME_SHIFT_S)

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
    print(f"timeline points used (within [start,end]): {len(sweep.timeline_v)}")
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
    if "ch0" in df.columns:
        print(f"Max counts: {max(df['ch0'])}")
        print(f"Min counts: {min(df['ch0'])}")

    title = (
        f"{sweep.channel} | {TABLE}\n"
        f"{start_ts_used.strftime('%Y-%m-%d %H:%M:%S')} → {end_ts_used.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"V: {sweep.v_start}→{sweep.v_stop} step {sweep.v_step}, hold {sweep.hold_s}s | mode={AGG_MODE}"
    )

    # plot_vs_voltage(agg, value_cols, title)
    plot_vs_voltage_raw(df, sweep, schedule, value_cols, title)
    plot_vs_seconds(df, start_ts_used, value_cols, title)


if __name__ == "__main__":
    main()
