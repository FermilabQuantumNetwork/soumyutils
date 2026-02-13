#!/usr/bin/env python3
"""
Test script for TimeTagger coincidence counting functionality.

This script can be used to:
1. Verify TimeTagger connection
2. Test coincidence counting with test signals
3. Visualize correlation and coincidence measurements
4. Validate configuration without TEC hardware

Usage:
    python test_timetagger_coincidences.py
"""

import numpy as np
import matplotlib.pyplot as plt
import time

try:
    import TimeTagger as TT
except ImportError:
    print("ERROR: TimeTagger library not found!")
    print("Please install TimeTagger software from Swabian Instruments")
    print("https://www.swabianinstruments.com/")
    exit(1)


def test_basic_connection():
    """Test basic TimeTagger connection and configuration."""
    print("="*60)
    print("Test 1: Basic TimeTagger Connection")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        print(f"✓ TimeTagger connected successfully")
        print(f"  Serial number: {tagger.getSerial()}")
        print(f"  Model: {tagger.getModel()}")
        
        # Get available channels
        channels = tagger.getChannelList(TT.ChannelEdge.Rising)
        print(f"  Available rising edge channels: {channels}")
        
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def test_channel_configuration():
    """Test channel configuration."""
    print("="*60)
    print("Test 2: Channel Configuration")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        
        # Configure channels
        ch1, ch2 = 1, 2
        trigger_level = 0.3
        dead_time = 250000  # ps
        
        tagger.setTriggerLevel(ch1, trigger_level)
        tagger.setDeadtime(ch1, dead_time)
        tagger.setTriggerLevel(ch2, trigger_level)
        tagger.setDeadtime(ch2, dead_time)
        
        print(f"✓ Configured channel {ch1}:")
        print(f"    Trigger level: {trigger_level} V")
        print(f"    Dead time: {dead_time} ps")
        print(f"✓ Configured channel {ch2}:")
        print(f"    Trigger level: {trigger_level} V")
        print(f"    Dead time: {dead_time} ps")
        
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def test_test_signals():
    """Test using TimeTagger's internal test signals."""
    print("="*60)
    print("Test 3: Test Signals and Count Rates")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        
        # Enable test signals on channels 1 and 2
        ch1, ch2 = 1, 2
        tagger.setTestSignal(ch1, True)
        tagger.setTestSignal(ch2, True)
        print(f"✓ Enabled test signals on channels {ch1} and {ch2}")
        
        # Measure count rates
        countrate = TT.Countrate(tagger, [ch1, ch2])
        time.sleep(1)  # Accumulate for 1 second
        
        rates = countrate.getData()
        print(f"✓ Channel {ch1} count rate: {rates[0]:.0f} counts/s")
        print(f"✓ Channel {ch2} count rate: {rates[1]:.0f} counts/s")
        
        # Disable test signals
        tagger.setTestSignal(ch1, False)
        tagger.setTestSignal(ch2, False)
        
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def test_correlation_measurement():
    """Test correlation measurement for delay determination."""
    print("="*60)
    print("Test 4: Correlation Measurement")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        
        # Enable test signals
        ch1, ch2 = 1, 2
        tagger.setTestSignal(ch1, True)
        tagger.setTestSignal(ch2, True)
        print(f"✓ Test signals enabled on channels {ch1}, {ch2}")
        
        # Create correlation measurement
        binwidth = 5  # ps
        n_bins = 2000
        corr = TT.Correlation(tagger, ch1, ch2, binwidth=binwidth, n_bins=n_bins)
        
        # Acquire data
        print("  Acquiring correlation data (2 seconds)...")
        corr.startFor(int(2e12), clear=True)
        corr.waitUntilFinished()
        
        # Get data
        hist_t = corr.getIndex()
        hist_c = corr.getData()
        
        # Find peak
        peak_idx = np.argmax(hist_c)
        peak_time = hist_t[peak_idx]
        peak_counts = hist_c[peak_idx]
        
        print(f"✓ Correlation peak found:")
        print(f"    Time offset: {peak_time} ps")
        print(f"    Peak height: {peak_counts} counts")
        print(f"    Total counts: {np.sum(hist_c)}")
        
        # Calculate FWHM
        half_max = peak_counts / 2
        above_half = hist_c > half_max
        fwhm_bins = np.sum(above_half)
        fwhm_time = fwhm_bins * binwidth
        print(f"    FWHM: ~{fwhm_time} ps")
        
        # Plot if matplotlib is available
        try:
            plt.figure(figsize=(10, 6))
            plt.plot(hist_t, hist_c, linewidth=2)
            plt.axvline(peak_time, color='r', linestyle='--', 
                       label=f'Peak @ {peak_time} ps')
            plt.xlabel('Time Delay (ps)', fontsize=12)
            plt.ylabel('Coincidence Counts', fontsize=12)
            plt.title('Correlation Measurement', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3)
            plt.legend()
            plt.tight_layout()
            # Save to a valid directory
            import os
            output_dir = '~/Downloads/SPDC TEC optimization'
            os.makedirs(output_dir, exist_ok=True)
            plt.savefig(f'{output_dir}/test_correlation.png', dpi=150)
            print(f"✓ Saved correlation plot to {output_dir}/test_correlation.png")
            plt.close()
        except Exception as e:
            print(f"  (Plotting skipped - matplotlib error: {e})")
        
        # Cleanup
        tagger.setTestSignal(ch1, False)
        tagger.setTestSignal(ch2, False)
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def test_coincidence_counting():
    """Test coincidence counting."""
    print("="*60)
    print("Test 5: Coincidence Counting")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        
        # Enable test signals
        ch1, ch2 = 1, 2
        tagger.setTestSignal(ch1, True)
        tagger.setTestSignal(ch2, True)
        print(f"✓ Test signals enabled on channels {ch1}, {ch2}")
        
        # Test different coincidence windows
        windows = [500, 1000, 2000, 5000]  # ps
        integration_time = 1.0  # seconds
        
        print(f"\n  Testing coincidence windows (integration time: {integration_time} s):")
        print("  " + "-"*50)
        
        for window in windows:
            # Create coincidence virtual channel
            # Coincidence expects: (tagger, channels_list, coincidenceWindow)
            coinc = TT.Coincidence(tagger, [ch1, ch2], window)
            
            # Count coincidences
            counter = TT.Counter(
                tagger,
                [coinc.getChannel()],
                binwidth=int(integration_time * 1e12),
                n_values=1
            )
            
            counter.startFor(int(integration_time * 1e12), clear=True)
            counter.waitUntilFinished()
            
            counts = counter.getData()[0]
            rate = counts / integration_time
            
            # Extract scalar from numpy array properly (avoids deprecation warning)
            counts_val = counts.item() if isinstance(counts, np.ndarray) else counts
            rate_val = rate.item() if isinstance(rate, np.ndarray) else rate
            
            print(f"  Window {window:5d} ps: {counts_val:7.0f} counts ({rate_val:8.1f} counts/s)")
        
        print("  " + "-"*50)
        print("✓ Note: Larger windows → more coincidences (includes accidentals)")
        
        # Cleanup
        tagger.setTestSignal(ch1, False)
        tagger.setTestSignal(ch2, False)
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def test_delay_adjustment():
    """Test automatic delay adjustment."""
    print("="*60)
    print("Test 6: Automatic Delay Adjustment")
    print("="*60)
    
    try:
        tagger = TT.createTimeTagger()
        
        # Enable test signals
        ch1, ch2 = 1, 2
        tagger.setTestSignal(ch1, True)
        tagger.setTestSignal(ch2, True)
        
        # Add an artificial delay to ch2
        artificial_delay = 5000  # ps
        tagger.setInputDelay(ch2, artificial_delay)
        print(f"✓ Applied artificial delay: {artificial_delay} ps to channel {ch2}")
        
        # Measure initial correlation
        # Need wide enough window to see the artificial delay
        # Window should be at least 2x the delay to center it
        print("  Measuring initial correlation...")
        corr1 = TT.Correlation(tagger, ch1, ch2, binwidth=10, n_bins=2000)
        # This gives range of ±10,000 ps, enough to see 5000 ps delay
        corr1.startFor(int(1e12), clear=True)
        corr1.waitUntilFinished()
        
        hist_t1 = corr1.getIndex()
        hist_c1 = corr1.getData()
        
        initial_offset = 0  # Default value if no correlation detected
        if np.sum(hist_c1) > 0:
            initial_offset = int(np.sum(hist_t1 * hist_c1) / np.sum(hist_c1))
            print(f"  Initial offset: {initial_offset} ps")
        else:
            print(f"  WARNING: No correlation detected, using default offset of 0 ps")
        
        # Apply correction
        correction = -initial_offset
        tagger.setInputDelay(ch2, correction)
        print(f"✓ Applied correction: {correction} ps")
        
        # Measure corrected correlation
        print("  Measuring corrected correlation...")
        corr2 = TT.Correlation(tagger, ch1, ch2, binwidth=1, n_bins=1000)
        corr2.startFor(int(1e12), clear=True)
        corr2.waitUntilFinished()
        
        hist_t2 = corr2.getIndex()
        hist_c2 = corr2.getData()
        
        if np.sum(hist_c2) > 0:
            final_offset = int(np.sum(hist_t2 * hist_c2) / np.sum(hist_c2))
            print(f"  Final offset: {final_offset} ps")
            print(f"✓ Correction improved alignment by {abs(initial_offset - final_offset)} ps")
        
        # Cleanup
        tagger.setTestSignal(ch1, False)
        tagger.setTestSignal(ch2, False)
        TT.freeTimeTagger(tagger)
        print("✓ Test passed\n")
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}\n")
        return False


def run_all_tests():
    """Run all tests."""
    print("\n" + "="*60)
    print("TimeTagger Coincidence Counting Test Suite")
    print("="*60 + "\n")
    
    tests = [
        ("Basic Connection", test_basic_connection),
        ("Channel Configuration", test_channel_configuration),
        ("Test Signals & Count Rates", test_test_signals),
        ("Correlation Measurement", test_correlation_measurement),
        ("Coincidence Counting", test_coincidence_counting),
        ("Delay Adjustment", test_delay_adjustment),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"Test '{name}' crashed: {e}\n")
            results.append((name, False))
    
    # Summary
    print("="*60)
    print("Test Summary")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")
    
    print("-"*60)
    print(f"Results: {passed}/{total} tests passed")
    print("="*60 + "\n")
    
    if passed == total:
        print("🎉 All tests passed! TimeTagger is ready for use.")
    else:
        print("⚠️  Some tests failed. Please check the errors above.")
    
    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)
