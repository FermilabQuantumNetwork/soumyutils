# SHG TEC Optimization with TimeTagger - Implementation Summary

## Overview

I've successfully modified your SHG TEC temperature optimization script to use **Swabian TimeTagger coincidence counting** instead of the Thorlabs power meter. The new implementation measures 2-fold photon coincidences as feedback for optimizing the TEC temperature.

## Files Delivered

### 1. **SHGScanTEC_TimeTagger.py** (Main Script)
The modified scanning script with two main classes:

- **`TimeTaggerCoincidenceCounter`**: Replaces `PowerMeter` class
  - Configures TimeTagger channels from YAML config
  - Automatically optimizes delays using correlation measurements
  - Measures 2-fold coincidences between two channels
  - Compatible with original `measure_power()` interface

- **`SHGController`**: Unchanged interface, works with new coincidence counter
  - `SHGScan()` now optimizes for maximum coincidence rate
  - Plots temperature vs coincidence rate
  - Returns optimal temperature and coincidence data

### 2. **config_example_timetagger.yaml** (Configuration Example)
Shows how to add TimeTagger parameters to your existing config:

```yaml
Charlie:
  TimeTagger:
    CoincidenceSettings:
      channel_1: 2
      channel_2: 5
      coincidence_window: 1000  # ps
      integration_time: 1.0  # seconds
    
    Channels:
      Ch2:
        ChannelID: 2
        TriggerLevel: 0.1  # Volts
        Deadtime: 250000   # ps
        DelayTime: 0       # ps (auto-adjusted)
```

### 3. **README_TimeTagger.md** (Comprehensive Documentation)
Complete guide including:
- Hardware/software requirements
- Installation instructions
- Usage examples (config file vs manual)
- How the automatic delay adjustment works
- Parameter guidelines and troubleshooting
- API reference
- Differences from original implementation

### 4. **test_timetagger_coincidences.py** (Test Suite)
Standalone test script to verify:
- TimeTagger connection
- Channel configuration
- Test signals and count rates
- Correlation measurements
- Coincidence counting with different windows
- Automatic delay adjustment

## Key Implementation Details

### Automatic Delay Adjustment
Following the Swabian documentation example, the script:

1. **Measures correlation** between the two detector channels
2. **Calculates delay offset** as center-of-mass of correlation peak:
   ```python
   delay_offset = ∫ t·C(t)dt / ∫ C(t)dt
   ```
3. **Applies correction** to align signals in time
4. **Verifies alignment** with second measurement

This happens automatically during initialization, ensuring maximum coincidence sensitivity.

### Coincidence Measurement
The measurement uses TimeTagger's virtual channels:

```python
# Create coincidence virtual channel
coinc = TT.Coincidence(tagger, channel_1, channel_2, 
                       coincidenceWindow=1000)  # ps

# Count coincidences
counter = TT.Counter(tagger, [coinc.getChannel()], 
                    binwidth=integration_time, n_values=1)

# Returns: coincidence rate (counts/second)
```

### Configuration from YAML
All parameters load from your existing config structure:

- Channel numbers from `TimeTagger.Channels`
- Trigger levels, dead times, initial delays per channel
- Coincidence window and integration time
- Compatible with your existing Alice/Bob/Charlie structure

## Usage Example

### Quick Start (Using Your Config)

```python
# Initialize from config file
timetagger_counter = TimeTaggerCoincidenceCounter(
    filename="config_4ch.yaml",
    user="Charlie"
)

shg_controller = SHGController(
    filename="config_4ch.yaml", 
    user="Charlie"
)

# Run temperature scan
temp_data = shg_controller.SHGScan(
    measurement_inst=timetagger_counter,
    temp_range=(40, 50),
    step_size=0.5,
    channel=waveguide_channel
)

# Find optimal temperature
temps, rates = zip(*temp_data)
optimal_temp = temps[np.argmax(rates)]
```

### Manual Configuration

```python
# Direct parameter specification
timetagger_params = {
    "channel_1": 2,
    "channel_2": 5,
    "trigger_level_1": 0.1,
    "trigger_level_2": 0.1,
    "coincidence_window": 1000,  # ps
    "integration_time": 1.0,  # seconds
}

timetagger_counter = TimeTaggerCoincidenceCounter(
    params=timetagger_params
)
```

## Integration with Your Codebase

### What Stays the Same
- `SHGController` class interface (same methods, parameters)
- YAML config file structure (just add TimeTagger section)
- Overall workflow: scan temperatures → find optimum → set TEC
- Supporting functions (plot utilities, etc.)

### What's New
- `TimeTaggerCoincidenceCounter` replaces `PowerMeter`
- Returns coincidence rate instead of optical power
- Automatic delay optimization on startup
- New config section for TimeTagger parameters

### Drop-in Replacement
The new coincidence counter maintains the same interface:

```python
# Old: power_meter.measure_power()
# New: timetagger_counter.measure_power()
# Both return a single float value
```

So `SHGController.SHGScan()` works without modification!

## Testing Before Hardware Use

Run the test suite to verify TimeTagger setup:

```bash
python test_timetagger_coincidences.py
```

This tests all functionality using TimeTagger's internal test signals - no external hardware needed.

## Parameter Guidelines

### Typical Values for Quantum Experiments

| Parameter | Recommended Range | Notes |
|-----------|------------------|-------|
| Trigger Level | 0.05-0.2 V | Just above noise floor |
| Dead Time | 50,000-500,000 ps | Match detector specs |
| Coincidence Window | 500-2000 ps | Smaller = cleaner signal |
| Integration Time | 0.5-5 seconds | Trade stats vs speed |

### For Your CW Entanglement Experiment

Based on your config showing channels 2 & 5 for coincidences:

```yaml
CoincidenceSettings:
  channel_1: 2  # Alice detector
  channel_2: 5  # Bob detector
  coincidence_window: 1000  # 1 ns is good starting point
  integration_time: 2.0  # 2 seconds for good statistics
```

## Next Steps

1. **Update your config file** - Add TimeTagger section to `config_4ch.yaml`
2. **Test TimeTagger connection** - Run `test_timetagger_coincidences.py`
3. **Verify coincidences** - Check you see correlation between your channels
4. **Run temperature scan** - Use `SHGScanTEC_TimeTagger.py`
5. **Optimize and iterate** - Adjust parameters based on results

## Questions to Consider

1. **Which channels?** - I used Ch2 and Ch5 from your config, but verify these are correct
2. **Coincidence window?** - Start with 1000 ps, adjust based on detector jitter
3. **Integration time?** - Balance between measurement quality and scan speed
4. **Temperature range?** - Your config shows ~43-44°C current temps; what range to scan?

## Advantages of TimeTagger Approach

✓ Direct measure of quantum correlations (not just power)
✓ More sensitive to entanglement quality
✓ Filters out uncorrelated background
✓ Automatic delay optimization
✓ Real-time coincidence monitoring
✓ Flexible window tuning for your specific setup

## Comparison with Original

| Metric | Power Meter | TimeTagger |
|--------|-------------|------------|
| **What it measures** | Total SHG power | Correlated photon pairs |
| **Optimization goal** | Classical efficiency | Quantum correlation |
| **Background rejection** | None | Excellent (coincidence window) |
| **Setup complexity** | Simple | Moderate (delay tuning) |
| **Best for** | SHG power optimization | Entanglement optimization |

The TimeTagger approach is **ideal for your CW entanglement experiment** because it directly optimizes the metric you care about: coincidence counts between Alice and Bob's detectors.

## Support

- **README_TimeTagger.md** - Comprehensive documentation
- **test_timetagger_coincidences.py** - Verify everything works
- **Swabian Docs** - https://www.swabianinstruments.com/static/documentation/TimeTagger/

All code is heavily commented and follows your existing structure. Let me know if you need any clarification or modifications!
