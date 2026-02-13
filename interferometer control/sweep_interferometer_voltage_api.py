import gradio as gr
import os
import time
import threading
from datetime import datetime, timedelta

import numpy as np
from Interferometer_v4_20250425 import Interferometer


# Initialize interferometer and connect LADAqs
interferometer = Interferometer(filename="IntParams.yaml")
interferometer.connect_LADAqs()

# Assign interferometer objects and voltage sources
int_obj_ch0 = interferometer.IntE  # Update as needed
int_obj_ch1 = interferometer.IntF  # Update as needed

voltage_sources = {
    0: interferometer.get_LADAq_for_interferometer('IntE'),
    1: interferometer.get_LADAq_for_interferometer('IntF')
}

# ---------------------------
# Sweep helpers / logging
# ---------------------------

# NOTE: IntE and IntF share the same LADAq serial device in your YAML (Connection: LADAq2: [IntE, IntF]) :contentReference[oaicite:4]{index=4}
# So we use a single lock to prevent concurrent writes to the same serial device.
_LADAQ_LOCK = threading.Lock()
MAX_VOLTAGE_V = 4.9

def _ensure_logdir() -> str:
    logdir = os.path.join(os.path.dirname(__file__), "logfiles")
    os.makedirs(logdir, exist_ok=True)
    return logdir

def _fmt_db_timestamp(dt: datetime) -> str:
    # Matches the format used in your SQL query script: 'YYYY-mm-dd HH:MM:SS' :contentReference[oaicite:5]{index=5}
    return dt.strftime("%Y-%m-%d %H:%M:%S")

def _make_voltage_list(v_start: float, v_stop: float, v_step: float) -> list[float]:
    if v_step == 0:
        raise ValueError("Step size cannot be 0.")

    # Validate limits
    for name, v in [("start", v_start), ("stop", v_stop)]:
        if v < 0 or v > MAX_VOLTAGE_V:
            raise ValueError(f"{name} voltage {v} V is out of range. Must be within [0, {MAX_VOLTAGE_V}] V.")

    # Special case: no sweep range
    if v_stop == v_start:
        return [float(np.round(v_start, 6))]

    direction = 1.0 if v_stop > v_start else -1.0
    step = abs(v_step) * direction

    # Must move in the correct direction
    if (v_stop - v_start) * step <= 0:
        raise ValueError("Step sign/direction is inconsistent with start→stop direction.")

    # Enforce: (stop-start) is an integer multiple of step (within tolerance)
    span = v_stop - v_start
    n = span / step  # should be positive
    n_round = round(n)
    if not np.isfinite(n):
        raise ValueError("Invalid numeric sweep parameters.")
    if abs(n - n_round) > 1e-9:
        # Explain constraint explicitly
        raise ValueError(
            "Invalid sweep: (stop - start) must be an integer multiple of step.\n"
            f"Given: start={v_start}, stop={v_stop}, step={v_step} → (stop-start)/step = {n} (not an integer)."
        )

    # Build inclusive list: v_start, v_start+step, ..., v_stop
    count = int(n_round)
    voltages = [v_start + k * step for k in range(count + 1)]

    # Final limit check (paranoia against rounding)
    for v in voltages:
        if v < -1e-12 or v > MAX_VOLTAGE_V + 1e-12:
            raise ValueError(f"Sweep voltage {v} V is out of range [0, {MAX_VOLTAGE_V}] V.")

    return [float(np.round(v, 6)) for v in voltages]


def _write_sweep_log(
    channel_label: str,
    start_ts: str,
    end_ts: str,
    v_start: float,
    v_stop: float,
    v_step: float,
    hold_s: float,
) -> str:
    logdir = _ensure_logdir()
    fname = time.strftime("%Y%m%d%H%M%S") + ".log"
    fpath = os.path.join(logdir, fname)

    lines = [
        f"channel: {channel_label}",
        f"start_timestamp: {start_ts}",
        f"end_timestamp: {end_ts}",
        f"start_voltage_V: {v_start}",
        f"stop_voltage_V: {v_stop}",
        f"step_voltage_V: {v_step}",
        f"hold_time_s: {hold_s}",
    ]
    with open(fpath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return fpath

def run_sweep_generator(
    channel_index: int,
    v_start: float,
    v_stop: float,
    v_step: float,
    hold_s: float,
):
    """
    Gradio generator: yields live updates for the selected channel sweep.
    Outputs: (live_voltage_str, progress_str, status_str, completed_str)
    """
    if channel_index == 0:
        int_obj = int_obj_ch0
        vsrc = voltage_sources[0]
        channel_label = "Channel 0 (IntE)"
    else:
        int_obj = int_obj_ch1
        vsrc = voltage_sources[1]
        channel_label = "Channel 1 (IntF)"

    # Basic validation
    if hold_s is None or hold_s < 0:
        raise gr.Error("Hold time must be >= 0 seconds.")
    if v_step is None or v_step == 0:
        raise gr.Error("Step size cannot be 0.")


    try:
        voltages = _make_voltage_list(v_start, v_stop, v_step)
        if len(voltages) == 0:
            yield ("", "", "Error: voltage list is empty (check start/stop/step).", "❌")
            return

        # 1) Ramp to start voltage using same mechanism as Apply Voltages (SetIntPhase ramps) :contentReference[oaicite:6]{index=6}
        yield (f"{int_obj.V:.3f} V", f"0 / {len(voltages)}", f"[{channel_label}] Ramping to start voltage: {v_start:.3f} V", "")
        with _LADAQ_LOCK:
            interferometer.SetIntPhase(interferometer_name=int_obj, voltage_source=vsrc, voltage=float(v_start), sleep_time=0.1)

        # 2) Sweep, but define start_timestamp using your rule:
        # start_timestamp = (timestamp of first transition from start -> start+step) - hold_s

        start_ts = None

        for i, v in enumerate(voltages, start=1):
            # If this is the FIRST point beyond the start voltage, define T₁ and backdate by hold_s.
            # We treat "the moment voltage is changed from start to start+step" as the moment
            # we begin applying that first stepped voltage command.
            if start_ts is None and v != float(v_start):
                T1 = datetime.now()
                start_ts_dt = T1 - timedelta(seconds=float(hold_s))
                start_ts = _fmt_db_timestamp(start_ts_dt)
                yield (
                    f"{int_obj.V:.3f} V",
                    f"{i-1} / {len(voltages)}",
                    f"[{channel_label}] Start timestamp set to {start_ts} (T1 - hold_time). Beginning sweep…",
                    ""
                )

            with _LADAQ_LOCK:
                interferometer.SetIntPhase(interferometer_name=int_obj, voltage_source=vsrc, voltage=float(v), sleep_time=0.1)

            progress = f"{i} / {len(voltages)}"
            status = f"[{channel_label}] Sweeping… now at {v:.3f} V (hold {hold_s:.3f} s)"
            yield (f"{int_obj.V:.3f} V", progress, status, "")
            time.sleep(float(hold_s))

        # If there was no transition beyond start (start==stop), define start_ts sensibly
        if start_ts is None:
            # No step beyond start exists. We'll define start_ts as "now - hold_s" at the moment we finish
            # applying the (single) start/stop voltage.
            start_ts_dt = datetime.now() - timedelta(seconds=float(hold_s))
            start_ts = _fmt_db_timestamp(start_ts_dt)


        # 4) Record end timestamp
        end_ts = _fmt_db_timestamp(datetime.now())
        yield (f"{int_obj.V:.3f} V", f"{len(voltages)} / {len(voltages)}", f"[{channel_label}] Sweep ended at {end_ts}. Ramping down to 0 V…", "")

        # 5) Ramp down to 0 V
        with _LADAQ_LOCK:
            interferometer.SetIntPhase(interferometer_name=int_obj, voltage_source=vsrc, voltage=0.0, sleep_time=0.1)

        # 6) Write log
        log_path = _write_sweep_log(
            channel_label=channel_label,
            start_ts=start_ts,
            end_ts=end_ts,
            v_start=float(v_start),
            v_stop=float(v_stop),
            v_step=float(v_step),
            hold_s=float(hold_s),
        )

        yield (f"{int_obj.V:.3f} V", f"{len(voltages)} / {len(voltages)}", f"[{channel_label}] ✅ Completed. Log written: {log_path}", "✅ Completed")
        return

    except Exception as e:
        raise gr.Error(f"[{channel_label}] {e}")


# Control function to apply voltage based on toggles and inputs
def control_voltage(on0, voltage0, on1, voltage1):
    display_voltages = {}

    if on0:
        interferometer.SetIntPhase(
            interferometer_name=int_obj_ch0,
            voltage_source=voltage_sources[0],
            voltage=voltage0,
            sleep_time=0.1
        )
        display_voltages["Channel 0"] = f"{int_obj_ch0.V:.3f} V"
    else:
        display_voltages["Channel 0"] = "OFF"

    if on1:
        interferometer.SetIntPhase(
            interferometer_name=int_obj_ch1,
            voltage_source=voltage_sources[1],
            voltage=voltage1,
            sleep_time=0.1
        )
        display_voltages["Channel 1"] = f"{int_obj_ch1.V:.3f} V"
    else:
        display_voltages["Channel 1"] = "OFF"

    return display_voltages["Channel 0"], display_voltages["Channel 1"]

# Gradio UI
with gr.Blocks() as demo:
    gr.Image(value="INQNET_logo.jpg", show_label=False, height=80)  # Replace with your actual logo filename
    gr.Markdown("## INQNET — Interferometer Control")

    with gr.Row():
        with gr.Column():
            gr.Markdown("### Channel 0")
            ch0_on = gr.Checkbox(label="Enable Channel 0", value=True)
            ch0_input = gr.Number(label="Set Voltage (V)", value=2.5, minimum=0.0, maximum=5.0, step=0.1)
            ch0_slider = gr.Slider(minimum=0, maximum=5, step=0.01, value=2.5, label="Adjust Voltage 0")

        with gr.Column():
            gr.Markdown("### Channel 1")
            ch1_on = gr.Checkbox(label="Enable Channel 1", value=True)
            ch1_input = gr.Number(label="Set Voltage (V)", value=2.5, minimum=0.0, maximum=5.0, step=0.1)
            ch1_slider = gr.Slider(minimum=0, maximum=5, step=0.01, value=2.5, label="Adjust Voltage 1")

    # Sync sliders to number inputs
    ch0_slider.change(fn=lambda v: v, inputs=ch0_slider, outputs=ch0_input)
    ch1_slider.change(fn=lambda v: v, inputs=ch1_slider, outputs=ch1_input)

    with gr.Row():
        apply_btn = gr.Button("Apply Voltages")

    with gr.Row():
        output0 = gr.Textbox(label="Channel 0 Voltage", interactive=False)
        output1 = gr.Textbox(label="Channel 1 Voltage", interactive=False)
    
    gr.Markdown("## Voltage sweep settings")

    with gr.Row():
        # -------- Channel 0 sweep --------
        with gr.Column():
            gr.Markdown("### Channel 0 sweep")

            ch0_sweep_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=4.9, step=0.001)
            ch0_sweep_stop  = gr.Number(label="Stop voltage (V)",  value=0.0, minimum=0.0, maximum=4.9, step=0.001)
            ch0_sweep_step  = gr.Number(label="Step size (V)",     value=0.001, minimum=0.000001, maximum=5.0, step=0.001)
            ch0_sweep_hold  = gr.Number(label="Hold time per step (s)", value=0.1, minimum=0.0, maximum=3600.0, step=0.01)

            ch0_run_btn = gr.Button("Run sweep (Channel 0)")

            ch0_live_voltage = gr.Textbox(label="Channel 0 live voltage", interactive=False)
            ch0_progress     = gr.Textbox(label="Channel 0 progress", interactive=False)
            ch0_status       = gr.Textbox(label="Channel 0 status", interactive=False)
            ch0_done         = gr.Textbox(label="Channel 0 sweep complete?", interactive=False)

        # -------- Channel 1 sweep --------
        with gr.Column():
            gr.Markdown("### Channel 1 sweep")

            ch1_sweep_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=4.9, step=0.001)
            ch1_sweep_stop  = gr.Number(label="Stop voltage (V)",  value=0.0, minimum=0.0, maximum=4.9, step=0.001)
            ch1_sweep_step  = gr.Number(label="Step size (V)",     value=0.001, minimum=0.000001, maximum=5.0, step=0.001)
            ch1_sweep_hold  = gr.Number(label="Hold time per step (s)", value=0.1, minimum=0.0, maximum=3600.0, step=0.01)

            ch1_run_btn = gr.Button("Run sweep (Channel 1)")

            ch1_live_voltage = gr.Textbox(label="Channel 1 live voltage", interactive=False)
            ch1_progress     = gr.Textbox(label="Channel 1 progress", interactive=False)
            ch1_status       = gr.Textbox(label="Channel 1 status", interactive=False)
            ch1_done         = gr.Textbox(label="Channel 1 sweep complete?", interactive=False)


    ch0_idx = gr.State(0)
    ch1_idx = gr.State(1)
        


    # Link apply button to control function
    apply_btn.click(
        fn=control_voltage,
        inputs=[ch0_on, ch0_input, ch1_on, ch1_input],
        outputs=[output0, output1]
    )

        # ---------------------------
    # Sweep button wiring
    # ---------------------------

    # Channel 0 sweep
    ch0_run_btn.click(
        fn=run_sweep_generator,
        inputs=[ch0_idx, ch0_sweep_start, ch0_sweep_stop, ch0_sweep_step, ch0_sweep_hold],
        outputs=[ch0_live_voltage, ch0_progress, ch0_status, ch0_done],
    )

    # Channel 1 sweep
    ch1_run_btn.click(
        fn=run_sweep_generator,
        inputs=[ch1_idx, ch1_sweep_start, ch1_sweep_stop, ch1_sweep_step, ch1_sweep_hold],
        outputs=[ch1_live_voltage, ch1_progress, ch1_status, ch1_done],
    )



if __name__ == "__main__":
    demo.queue()  # better UX for generator/live updates
    demo.launch()

