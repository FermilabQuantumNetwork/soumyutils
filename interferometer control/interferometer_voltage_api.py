import gradio as gr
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
        with gr.Column():
            gr.Markdown("### Channel 0 sweep")
            ch1_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch1_stop = gr.Number(label="Stop voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch1_step = gr.Number(label="Step size (V)", value=0.001, minimum=0.001, maximum=5.0, step=0.001)
        with gr.Column():
            gr.Markdown("### Channel 1 sweep")
            ch2_start = gr.Number(label="Start voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch2_stop = gr.Number(label="Stop voltage (V)", value=0.0, minimum=0.0, maximum=5.0, step=0.1)
            ch2_step = gr.Number(label="Step size (V)", value=0.001, minimum=0.001, maximum=5.0, step=0.001)

            


    # Link apply button to control function
    apply_btn.click(
        fn=control_voltage,
        inputs=[ch0_on, ch0_input, ch1_on, ch1_input],
        outputs=[output0, output1]
    )

# Run the app
if __name__ == "__main__":
    demo.launch()
