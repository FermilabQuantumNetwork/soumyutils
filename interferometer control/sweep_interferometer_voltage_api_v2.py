#!/usr/bin/env python3

import os
import time
import math
import csv
from datetime import datetime, timedelta

import gradio as gr
from Interferometer_v4_20250425 import Interferometer


# =========================
# Hardware init
# =========================
PARAMS_YAML = "IntParams.yaml"

interferometer = Interferometer(filename=PARAMS_YAML)
interferometer.connect_LADAqs()

int_obj_ch0 = interferometer.IntE
int_obj_ch1 = interferometer.IntF

voltage_sources = {
    0: interferometer.get_LADAq_for_interferometer("IntE"),
    1: interferometer.get_LADAq_for_interferometer("IntF"),
}

int_objs = {0: int_obj_ch0, 1: int_obj_ch1}


# =========================
# Logging (single combined .log with metadata + CSV timeline)
# =========================
def _ensure_log_dir() -> str:
    d = "logfiles"
    os.makedirs(d, exist_ok=True)
    return d


def _ts_ms(dt: datetime | None = None) -> str:
    # 2026-01-08 15:04:05.123
    dt = dt or datetime.now()
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


class SweepCombinedLog:
    """
    Writes one file: logfiles/<run_id>.log

    Structure:
      # key: value
      # key: value
      ...
      # --- CSV: voltage timeline (arrived-at timestamps) ---
      datetimestamp,voltage_V
      2026-...,...          <-- CSV rows
      ...

    Also allows writing timestamped comment lines (e.g. yield/debug) prefixed with '#'.
    """

    def __init__(self, run_id: str, channel_label: str, log_dir: str = "logfiles"):
        os.makedirs(log_dir, exist_ok=True)
        self.path = os.path.join(log_dir, f"{run_id}.log")
        self._fh = open(self.path, "w", encoding="utf-8", newline="")
        self._csv = csv.writer(self._fh)
        self._csv_started = False
        self.run_id = run_id
        self.channel_label = channel_label

        # Minimal initial metadata
        self.write_metadata(run_id=run_id, channel=channel_label, created_local=_ts_ms())

    def write_metadata(self, **kv):
        for k, v in kv.items():
            self._fh.write(f"# {k}: {v}\n")
        self._fh.flush()

    def comment(self, msg: str):
        line = f"# [{_ts_ms()}] {msg}\n"
        self._fh.write(line)
        self._fh.flush()

    def _start_csv_if_needed(self):
        if not self._csv_started:
            self._fh.write("# --- CSV: voltage timeline (arrived-at timestamps) ---\n")
            self._csv.writerow(["datetimestamp", "voltage_V"])
            self._csv_started = True
            self._fh.flush()

    def log_voltage_reached(self, voltage_v: float, when: datetime | None = None):
        """
        Append a CSV row indicating the moment a voltage was *reached* (arrived-at).
        """
        self._start_csv_if_needed()
        when = when or datetime.now()
        self._csv.writerow([_ts_ms(when), f"{float(voltage_v):.9f}"])
        self._fh.flush()

    def close(self):
        try:
            self._fh.close()
        except Exception:
            pass


# =========================
# Helpers
# =========================
def _debug_print_and_log(log: SweepCombinedLog, msg: str):
    """
    Timestamped to terminal + to logfile (as a comment line).
    """
    line = f"[{_ts_ms()}] {msg}"
    print(line, flush=True)
    try:
        log.comment(msg)
    except Exception:
        pass


def _is_integer_multiple_span(v_start: float, v_stop: float, v_step: float, tol: float = 1e-9) -> bool:
    """
    Enforce: (stop - start) must be an integer multiple of step.
    """
    if v_step == 0:
        return False
    n = (v_stop - v_start) / v_step
    return abs(n - round(n)) <= tol


def _make_schedule(v_start: float, v_stop: float, v_step: float) -> list[float]:
    """
    Inclusive schedule: [v_start, v_start+step, ..., v_stop]
    Handles increasing or decreasing sweeps depending on sign of v_step or stop-start.
    """
    if not _is_integer_multiple_span(v_start, v_stop, v_step):
        raise ValueError("Invalid sweep: (stop - start) must be an integer multiple of step.")

    if math.isclose(v_start, v_stop, rel_tol=0, abs_tol=1e-12):
        return [float(v_start)]

    # Use the sign of (v_stop - v_start) to decide direction; v_step magnitude sets spacing
    direction = 1.0 if (v_stop - v_start) > 0 else -1.0
    step = abs(v_step) * direction

    n_steps = int(round((v_stop - v_start) / step))
    schedule = [float(v_start + k * step) for k in range(n_steps + 1)]
    schedule[-1] = float(v_stop)  # snap final
    return schedule


def _ramp_to_voltage_with_logging(
    log: SweepCombinedLog,
    interf_obj,
    vsrc,
    target_v: float,
    ramp_step: float = 0.01,
    sleep_s: float = 0.1,
    ui_emit=None,  # optional callable(live_v, progress, status, done) -> tuple
):
    """
    Gradually ramp from current voltage to target voltage using SetIntPhase.
    Logs each reached voltage to CSV timeline.
    """
    cur = float(getattr(interf_obj, "V", 0.0))
    if math.isclose(cur, target_v, rel_tol=0, abs_tol=1e-9):
        # Still log “arrived” (useful for alignment)
        log.log_voltage_reached(float(getattr(interf_obj, "V", target_v)))
        return

    direction = 1.0 if target_v > cur else -1.0
    step = abs(ramp_step) * direction
    v = cur

    while (direction > 0 and v + step < target_v) or (direction < 0 and v + step > target_v):
        v = v + step
        interferometer.SetIntPhase(interferometer_name=interf_obj, voltage_source=vsrc, voltage=v, sleep_time=sleep_s)
        # “arrived at” after SetIntPhase returns + object updated
        log.log_voltage_reached(float(getattr(interf_obj, "V", v)))
        if ui_emit is not None:
            yield ui_emit(f"{float(getattr(interf_obj, 'V', v)):.3f} V", "—", "ramping…", "")

    interferometer.SetIntPhase(interferometer_name=interf_obj, voltage_source=vsrc, voltage=target_v, sleep_time=sleep_s)
    log.log_voltage_reached(float(getattr(interf_obj, "V", target_v)))
    if ui_emit is not None:
        yield ui_emit(f"{float(getattr(interf_obj, 'V', target_v)):.3f} V", "—", "ramping…", "")


# =========================
# Manual apply voltages
# =========================
def control_voltage(on0, voltage0, on1, voltage1):
    if on0:
        interferometer.SetIntPhase(interferometer_name=int_obj_ch0, voltage_source=voltage_sources[0], voltage=voltage0, sleep_time=0.1)
        out0 = f"{float(getattr(int_obj_ch0, 'V', voltage0)):.3f} V"
    else:
        out0 = "OFF"

    if on1:
        interferometer.SetIntPhase(interferometer_name=int_obj_ch1, voltage_source=voltage_sources[1], voltage=voltage1, sleep_time=0.1)
        out1 = f"{float(getattr(int_obj_ch1, 'V', voltage1)):.3f} V"
    else:
        out1 = "OFF"

    return out0, out1


# =========================
# Sweep generator (streams UI via yield; logs yields + voltage timeline)
# =========================
def run_sweep_generator(channel_idx: int, v_start: float, v_stop: float, v_step: float, hold_s: float):
    """
    Streaming sweep with combined logfile:
      - metadata header
      - CSV block: datetimestamp, voltage_V  (arrived-at timestamps)
    Also prints/logs each UI yield event.
    """
    run_id = datetime.now().strftime("%Y%m%d%H%M%S")
    ch_label = f"Channel {channel_idx}"

    log = SweepCombinedLog(run_id=run_id, channel_label=ch_label, log_dir=_ensure_log_dir())

    def emit(live_v: str, progress: str, status: str, done: str):
        _debug_print_and_log(log, f"YIELD | live_v={live_v!r} | progress={progress!r} | status={status!r} | done={done!r}")
        return (live_v, progress, status, done)

    try:
        # Validate
        if hold_s <= 0:
            raise gr.Error("Hold time must be > 0 seconds.")

        if v_step == 0:
            raise gr.Error("Step size cannot be 0.")

        if not _is_integer_multiple_span(v_start, v_stop, v_step):
            raise gr.Error("Invalid input: (stop - start) must be an integer multiple of step.")

        schedule = _make_schedule(v_start, v_stop, v_step)

        interf_obj = int_objs[int(channel_idx)]
        vsrc = voltage_sources[int(channel_idx)]

        # Metadata (static)
        log.write_metadata(
            start_voltage_V=v_start,
            stop_voltage_V=v_stop,
            step_voltage_V=v_step,
            hold_time_s=hold_s,
            schedule_points=len(schedule),
        )

        _debug_print_and_log(log, f"RUN START {ch_label} run_id={run_id}")
        _debug_print_and_log(log, f"logfile: {log.path}")

        # Initial UI
        cur_v = float(getattr(interf_obj, "V", 0.0))
        yield emit(f"{cur_v:.3f} V", "0%", f"{ch_label}: preparing…", "")

        # Ramp to start voltage (log timeline points as we arrive)
        cur_v = float(getattr(interf_obj, "V", 0.0))
        if not math.isclose(cur_v, v_start, rel_tol=0, abs_tol=1e-9):
            _debug_print_and_log(log, f"{ch_label}: ramping to start from {cur_v:.6f} -> {v_start:.6f}")
            yield emit(f"{cur_v:.3f} V", "—", f"{ch_label}: ramping to start…", "")

            # Stream ramp steps
            for _ in _ramp_to_voltage_with_logging(
                log=log,
                interf_obj=interf_obj,
                vsrc=vsrc,
                target_v=v_start,
                ramp_step=0.01,
                sleep_s=0.1,
                ui_emit=lambda lv, p, s, d: emit(lv, p, f"{ch_label}: {s}", d),
            ):
                yield _

        else:
            # Still log “arrived at start” to timeline
            log.log_voltage_reached(float(getattr(interf_obj, "V", v_start)))

        yield emit(f"{float(getattr(interf_obj, 'V', v_start)):.3f} V", "—", f"{ch_label}: at start voltage", "")

        # Hold at start voltage for hold_s before first step.
        # (This matches your earlier intent that start_timestamp corresponds to the first transition minus hold.)
        _debug_print_and_log(log, f"{ch_label}: holding at start for {hold_s}s")
        yield emit(f"{float(getattr(interf_obj, 'V', v_start)):.3f} V", "0%", f"{ch_label}: holding at start…", "")
        time.sleep(hold_s)

        # Record start_timestamp per your definition:
        # start_timestamp = (timestamp when we change from Vstart to Vstart+step) - hold_s
        if len(schedule) > 1:
            t1 = datetime.now()
            start_ts = t1 - timedelta(seconds=hold_s)
        else:
            t1 = datetime.now()
            start_ts = t1 - timedelta(seconds=hold_s)

        log.write_metadata(start_timestamp=start_ts.strftime("%Y-%m-%d %H:%M:%S"))
        _debug_print_and_log(log, f"{ch_label}: start_timestamp={start_ts.strftime('%Y-%m-%d %H:%M:%S')} (t1={_ts_ms(t1)})")

        # Sweep: set each voltage, log arrived-at timestamp immediately after SetIntPhase returns,
        # then hold for hold_s (except we already held once at start).
        n_points = len(schedule)

        # Ensure start voltage is logged as a reached point just before stepping (helps alignment)
        interferometer.SetIntPhase(interferometer_name=interf_obj, voltage_source=vsrc, voltage=schedule[0], sleep_time=0.1)
        log.log_voltage_reached(float(getattr(interf_obj, "V", schedule[0])))

        yield emit(f"{float(getattr(interf_obj, 'V', schedule[0])):.3f} V", f"1/{n_points}", f"{ch_label}: sweeping…", "")

        for i in range(1, n_points):
            v_set = schedule[i]
            _debug_print_and_log(log, f"{ch_label}: set voltage {v_set} (point {i+1}/{n_points})")

            interferometer.SetIntPhase(interferometer_name=interf_obj, voltage_source=vsrc, voltage=v_set, sleep_time=0.1)
            log.log_voltage_reached(float(getattr(interf_obj, "V", v_set)))

            pct = int(round((i + 1) / n_points * 100))
            yield emit(f"{float(getattr(interf_obj, 'V', v_set)):.3f} V", f"{pct}% ({i+1}/{n_points})", f"{ch_label}: holding…", "")
            time.sleep(hold_s)

        # End timestamp: immediately after last hold ends
        end_ts = datetime.now()
        log.write_metadata(end_timestamp=end_ts.strftime("%Y-%m-%d %H:%M:%S"))
        _debug_print_and_log(log, f"{ch_label}: end_timestamp={end_ts.strftime('%Y-%m-%d %H:%M:%S')}")

        # Ramp down to 0 V (log arrived-at points)
        _debug_print_and_log(log, f"{ch_label}: ramping down to 0 V")
        yield emit(f"{float(getattr(interf_obj, 'V', schedule[-1])):.3f} V", "—", f"{ch_label}: ramping down…", "")

        cur_v = float(getattr(interf_obj, "V", 0.0))
        if not math.isclose(cur_v, 0.0, rel_tol=0, abs_tol=1e-9):
            for _ in _ramp_to_voltage_with_logging(
                log=log,
                interf_obj=interf_obj,
                vsrc=vsrc,
                target_v=0.0,
                ramp_step=0.01,
                sleep_s=0.1,
                ui_emit=lambda lv, p, s, d: emit(lv, p, f"{ch_label}: {s}", d),
            ):
                yield _

        yield emit(f"{float(getattr(interf_obj, 'V', 0.0)):.3f} V", "100%", f"{ch_label}: complete", "✅")
        _debug_print_and_log(log, f"RUN END {ch_label} run_id={run_id}")

    except gr.Error as e:
        _debug_print_and_log(log, f"GRADIO ERROR: {str(e)}")
        yield emit("—", "—", f"{ch_label}: {str(e)}", "❌")
    except Exception as e:
        _debug_print_and_log(log, f"EXCEPTION: {repr(e)}")
        yield emit("—", "—", f"{ch_label}: Error: {e}", "❌")
    finally:
        log.close()


# =========================
# UI
# =========================
with gr.Blocks() as demo:
    gr.Markdown("## INQNET — Interferometer Control")

    # Manual apply section
    with gr.Row():
        with gr.Column():
            gr.Markdown("### Channel 0")
            ch0_on = gr.Checkbox(label="Enable Channel 0", value=True)
            ch0_input = gr.Number(label="Set Voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch0_slider = gr.Slider(minimum=0.0, maximum=5.0, step=0.01, value=0.0, label="Adjust Voltage 0")

        with gr.Column():
            gr.Markdown("### Channel 1")
            ch1_on = gr.Checkbox(label="Enable Channel 1", value=True)
            ch1_input = gr.Number(label="Set Voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch1_slider = gr.Slider(minimum=0.0, maximum=5.0, step=0.01, value=0.0, label="Adjust Voltage 1")

    ch0_slider.change(fn=lambda v: v, inputs=ch0_slider, outputs=ch0_input)
    ch1_slider.change(fn=lambda v: v, inputs=ch1_slider, outputs=ch1_input)

    with gr.Row():
        apply_btn = gr.Button("Apply Voltages")

    with gr.Row():
        output0 = gr.Textbox(label="Channel 0 Voltage", interactive=False)
        output1 = gr.Textbox(label="Channel 1 Voltage", interactive=False)

    apply_btn.click(
        fn=control_voltage,
        inputs=[ch0_on, ch0_input, ch1_on, ch1_input],
        outputs=[output0, output1],
    )

    gr.Markdown("## Voltage sweep settings")

    # Channel indices via State (avoids lambda-returning-generator bug)
    ch0_idx = gr.State(0)
    ch1_idx = gr.State(1)

    with gr.Row():
        with gr.Column():
            gr.Markdown("### Channel 0 sweep")
            s0_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            s0_stop  = gr.Number(label="Stop voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            s0_step  = gr.Number(label="Step size (V)", value=0.1, minimum=0.001, maximum=5.0, step=0.001)
            s0_hold  = gr.Number(label="Hold time per step (s)", value=2.0, minimum=0.01, maximum=3600.0, step=0.1)
            run0 = gr.Button("Run sweep (Channel 0)")

            live0 = gr.Textbox(label="Live voltage (Ch0)", interactive=False)
            prog0 = gr.Textbox(label="Progress (Ch0)", interactive=False)
            stat0 = gr.Textbox(label="Status (Ch0)", interactive=False)
            done0 = gr.Textbox(label="Completed (Ch0)", interactive=False)

        with gr.Column():
            gr.Markdown("### Channel 1 sweep")
            s1_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            s1_stop  = gr.Number(label="Stop voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            s1_step  = gr.Number(label="Step size (V)", value=0.1, minimum=0.001, maximum=5.0, step=0.001)
            s1_hold  = gr.Number(label="Hold time per step (s)", value=2.0, minimum=0.01, maximum=3600.0, step=0.1)
            run1 = gr.Button("Run sweep (Channel 1)")

            live1 = gr.Textbox(label="Live voltage (Ch1)", interactive=False)
            prog1 = gr.Textbox(label="Progress (Ch1)", interactive=False)
            stat1 = gr.Textbox(label="Status (Ch1)", interactive=False)
            done1 = gr.Textbox(label="Completed (Ch1)", interactive=False)

    # Attach generator directly (no lambda)
    run0.click(
        fn=run_sweep_generator,
        inputs=[ch0_idx, s0_start, s0_stop, s0_step, s0_hold],
        outputs=[live0, prog0, stat0, done0],
    )

    run1.click(
        fn=run_sweep_generator,
        inputs=[ch1_idx, s1_start, s1_stop, s1_step, s1_hold],
        outputs=[live1, prog1, stat1, done1],
    )

if __name__ == "__main__":
    demo.queue()
    demo.launch()
