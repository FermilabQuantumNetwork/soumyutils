# SHG TEC Temperature Optimization Using TimeTagger Coincidence Counting

## Overview

This script (`SHGScanTEC_TimeTagger.py`) optimizes the temperature of a TEC (Thermo-Electric Cooler) for Second Harmonic Generation (SHG) by using **coincidence counts from a Swabian TimeTagger** as the feedback parameter, instead of a power meter.

The script measures 2-fold photon coincidences between two detector channels while scanning the TEC temperature, allowing you to find the optimal temperature that maximizes quantum correlations or entanglement.

## Key Features

### 1. **TimeTagger Coincidence Counting**
- Replaces power meter measurements with 2-fold coincidence detection
- Measures correlated photon detection events between two channels
- Provides direct feedback on quantum correlation quality

### 2. **Automatic Delay Adjustment**
- Automatically measures correlation between channels to determine time offset
- Applies delay correction to align signals and maximize coincidences
- Follows Swabian's recommended "delay adjustment for coincidence detection" procedure

### 3. **Configurable Parameters**
All coincidence counting parameters can be specified via YAML config file:
- Channel numbers for coincidence detection
- Trigger voltage thresholds for each channel
- Dead times for each channel
- Initial delay guesses (auto-optimized during initialization)
- Coincidence time window
- Integration time per measurement

### 4. **Temperature Scanning**
- Scans TEC temperature over specified range
- Measures coincidence rate at each temperature point
- Finds optimal temperature for maximum coincidences
- Plots results with automatic identification of optimum

## Requirements

### Hardware
- Swabian Instruments TimeTagger (any model)
- SHG TEC Controller (serial communication)
- Two single-photon detectors connected to TimeTagger channels

### Software
- Python 3.6+
- TimeTagger Python library (installed with Swabian software)
- NumPy
- Matplotlib
- PySerial
- PyYAML

### Installation

```bash
# Install TimeTagger software from Swabian Instruments
# Download from: https://www.swabianinstruments.com/

# Install Python dependencies
pip install numpy matplotlib pyserial pyyaml
```

## Usage

### Method 1: Using Configuration File (Recommended)

1. **Configure your YAML file** with TimeTagger parameters:

```yaml
Charlie:
  TimeTagger:
    CoincidenceSettings:
      channel_1: 2  # First detector channel
      channel_2: 5  # Second detector channel
      coincidence_window: 1000  # ps
      integration_time: 1.0  # seconds
    
    Channels:
      Ch2:
        ChannelID: 2
        TriggerLevel: 0.1  # Volts
        Deadtime: 250000  # ps
        DelayTime: 0  # ps (auto-adjusted)
      Ch5:
        ChannelID: 5
        TriggerLevel: 0.1
        Deadtime: 250000
        DelayTime: 0
```

2. **Run the script**:

```python
python SHGScanTEC_TimeTagger.py
```

The script will:
- Load configuration from `config_4ch.yaml`
- Initialize TimeTagger with specified parameters
- Automatically optimize channel delays for maximum coincidences
- Scan temperature range and measure coincidence rates
- Plot results and identify optimal temperature

### Method 2: Manual Configuration

Set `use_configfile = False` in the `__main__` section and specify parameters directly:

```python
timetagger_params = {
    "channel_1": 2,
    "channel_2": 5,
    "trigger_level_1": 0.1,
    "trigger_level_2": 0.1,
    "dead_time_1": 250000,
    "dead_time_2": 250000,
    "coincidence_window": 1000,
    "integration_time": 1.0,
}
```

## How It Works

### 1. Initialization and Delay Optimization

When the `TimeTaggerCoincidenceCounter` is initialized:

```python
timetagger_counter = TimeTaggerCoincidenceCounter(filename="config.yaml", user="Charlie")
```

It performs the following steps:

1. **Loads configuration** from YAML file
2. **Connects to TimeTagger** and configures channels
3. **Measures correlation** between the two channels using `Correlation` measurement
4. **Calculates delay offset** as center-of-mass of correlation peak
5. **Applies correction** to align signals in time
6. **Verifies alignment** with second correlation measurement

This automatic alignment follows the Swabian documentation example and ensures maximum coincidence detection sensitivity.

### 2. Coincidence Measurement

The `measure_power()` method (maintains compatibility with original interface):

```python
coincidence_rate = timetagger_counter.measure_power()
```

Internally:
1. Creates `Coincidence` virtual channel combining the two input channels
2. Uses `Counter` measurement to count coincidence events
3. Returns coincidence rate (counts/second)

### 3. Temperature Scan

The temperature scan (`SHGScan` method):

```python
temp_coinc_data = shg_controller.SHGScan(
    measurement_inst=timetagger_counter,
    temp_range=(40, 50),
    step_size=0.5,
    stabilization_time=5.0
)
```

For each temperature:
1. Sets TEC temperature
2. Waits for stabilization
3. Measures coincidence rate
4. Records (temperature, coincidence_rate) pair

Returns list of measurements for analysis and plotting.

## Configuration Parameters

### TimeTagger Channel Settings

| Parameter | Type | Units | Description |
|-----------|------|-------|-------------|
| `ChannelID` | int | - | Physical channel number on TimeTagger |
| `TriggerLevel` | float | Volts | Voltage threshold for event detection |
| `Deadtime` | int | picoseconds | Minimum time between consecutive events |
| `DelayTime` | int | picoseconds | Initial delay guess (auto-optimized) |

### Coincidence Settings

| Parameter | Type | Units | Description |
|-----------|------|-------|-------------|
| `channel_1` | int | - | First channel for coincidences |
| `channel_2` | int | - | Second channel for coincidences |
| `coincidence_window` | int | picoseconds | Max time difference to count as coincidence |
| `integration_time` | float | seconds | Measurement integration time |

### Parameter Guidelines

**Trigger Levels:**
- Set just above noise floor of your detectors
- Typical values: 0.05-0.2 V for good SNR
- Too low → high dark counts; too high → miss real events

**Dead Times:**
- Should match or exceed detector dead time
- Typical values: 50,000-500,000 ps (50-500 ns)
- Prevents pile-up and afterpulsing artifacts

**Coincidence Window:**
- Depends on detector jitter and timing resolution
- Typical values: 500-2000 ps
- Smaller window → lower accidental coincidences, requires better alignment
- Larger window → more forgiving but higher background

**Integration Time:**
- Balance between statistics and scan duration
- Typical values: 0.5-5 seconds
- Longer → better statistics but slower scan

## Example Output

```
TimeTagger connected: 2131001234
Channel 2 configured: TriggerLevel=0.1V, Deadtime=250000ps, Delay=0ps
Channel 5 configured: TriggerLevel=0.1V, Deadtime=250000ps, Delay=0ps

Adjusting delays for coincidence detection...
Measured delay offset: -15234 ps
Applied delay correction: Channel 5 delay set to -15234 ps
Residual delay offset after correction: 127 ps

============================================================
Starting SHG TEC Temperature Scan with TimeTagger
============================================================

Temperature: 40.0 °C, Coincidence Rate: 1250.3 counts/s
Temperature: 40.5 °C, Coincidence Rate: 1389.7 counts/s
Temperature: 41.0 °C, Coincidence Rate: 1542.1 counts/s
...
Temperature: 45.5 °C, Coincidence Rate: 2847.6 counts/s
Temperature: 46.0 °C, Coincidence Rate: 2891.2 counts/s  <- Maximum
Temperature: 46.5 °C, Coincidence Rate: 2834.9 counts/s
...

============================================================
Scan Complete!
Optimal Temperature: 46.0 °C
Maximum Coincidence Rate: 2891.2 counts/s
============================================================
```

## Troubleshooting

### No Correlation Signal Detected

**Symptoms:** Warning message during delay adjustment
```
WARNING: No correlation signal detected. Check that signals are present on both channels.
```

**Solutions:**
- Verify both detectors are receiving light
- Check that signals are above trigger threshold
- Verify cable connections to TimeTagger
- Try enabling test signal: `tagger.setTestSignal(channel, True)`

### Low Coincidence Rates

**Possible causes:**
1. **Misaligned delays** - Run delay adjustment again or manually tune
2. **Coincidence window too small** - Try increasing to 2000-3000 ps
3. **Trigger levels wrong** - Adjust based on signal amplitudes
4. **Poor source quality** - Check your photon source

### High Background/Accidentals

**Possible causes:**
1. **Coincidence window too large** - Reduce to 500-1000 ps
2. **High dark counts** - Increase trigger levels
3. **Uncorrelated light** - Check source alignment and filtering

## Differences from Original Script

| Aspect | Original (Power Meter) | New (TimeTagger) |
|--------|------------------------|------------------|
| **Feedback Signal** | Optical power (mW) | Coincidence rate (counts/s) |
| **Measurement** | `PowerMeter.measure_power()` | `TimeTaggerCoincidenceCounter.measure_power()` |
| **Optimization Goal** | Maximize SHG power | Maximize quantum correlations |
| **Initialization** | Simple connection | Auto-delay optimization |
| **Parameters** | Wavelength, power range | Channels, triggers, windows, delays |
| **Best For** | Classical SHG efficiency | Quantum correlation/entanglement |

## API Reference

### TimeTaggerCoincidenceCounter

```python
class TimeTaggerCoincidenceCounter:
    def __init__(self, params=None, filename=None, user=None):
        """Initialize TimeTagger for coincidence counting."""
    
    def connect(self):
        """Connect to TimeTagger and configure channels."""
    
    def adjust_delays_for_coincidences(self):
        """Auto-optimize channel delays using correlation measurement."""
    
    def measure_power(self, N=1):
        """Measure coincidence rate (maintains PowerMeter interface)."""
        # Returns: float - coincidence rate in counts/second
    
    def measure_coincidences(self, integration_time=None):
        """Direct coincidence measurement."""
        # Returns: (rate, total_counts)
    
    def disconnect(self):
        """Clean up TimeTagger resources."""
```

### SHGController

```python
class SHGController:
    def SHGScan(self, measurement_inst, temp_range, step_size, 
                max_SHG_temp, stabilization_time, channel):
        """Scan temperature and measure coincidences."""
        # Returns: [(temp, coinc_rate), ...]
```

## Advanced Usage

### Custom Delay Tuning

If automatic delay adjustment doesn't work well:

```python
# Disable auto-adjustment by setting delays manually
timetagger_counter.delay_2 = -15000  # Set manually
timetagger_counter.tagger.setInputDelay(channel_2, -15000)
```

### Multiple Scans

```python
# Scan different waveguides
for wg in shg_controller.waveguides:
    temp_data = shg_controller.SHGScan(
        measurement_inst=timetagger_counter,
        temp_range=(wg.min_temp, wg.max_temp),
        channel=wg.VsrcCh
    )
    # Analyze results...
```

### Real-time Monitoring

```python
# Monitor coincidences in real-time
while True:
    rate, counts = timetagger_counter.measure_coincidences(integration_time=0.1)
    print(f"Current rate: {rate:.1f} c/s", end='\r')
    time.sleep(0.1)
```

## References

1. **Swabian Instruments TimeTagger Documentation**
   - Coincidence Counting Tutorial: https://www.swabianinstruments.com/static/documentation/TimeTagger/tutorials/CoincidenceCounting.html
   - API Reference: https://www.swabianinstruments.com/static/documentation/TimeTagger/

2. **Related Applications**
   - Hong-Ou-Mandel Interference
   - Quantum State Tomography
   - Entanglement Verification
   - Quantum Key Distribution (QKD)

## License

This script builds upon the original SHGScanTEC implementation and integrates with Swabian Instruments TimeTagger software.

## Support

For issues specific to:
- **TimeTagger hardware/software:** Contact Swabian Instruments support
- **TEC controller:** Refer to your hardware documentation
- **This script:** Check the troubleshooting section above

## Version History

- **v2.0** - TimeTagger coincidence counting implementation
  - Replaced PowerMeter with TimeTagger
  - Added automatic delay optimization
  - Added configurable coincidence parameters
  - Added real-time coincidence rate monitoring

- **v1.0** - Original PowerMeter-based implementation
