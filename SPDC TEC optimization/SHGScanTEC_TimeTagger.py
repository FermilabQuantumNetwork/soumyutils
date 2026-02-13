# SHG TEC scan helper using Swabian TimeTagger coincidence counting for feedback
# This version replaces the Thorlabs power meter with TimeTagger-based coincidence detection
# to optimize TEC temperature settings for maximum photon coincidences.

import time
import serial
import socket
import numpy as np
import matplotlib.pyplot as plt
from supportingfunctions import SupportFunc
import yaml
import os

# Import TimeTagger library
try:
    import TimeTagger as TT
except ImportError:
    print("WARNING: TimeTagger library not found. Please install it to use this script.")
    print("See: https://www.swabianinstruments.com/")
    TT = None


class TimeTaggerCoincidenceCounter:
    """
    Wrapper class for Swabian TimeTagger to measure 2-fold coincidences.
    This replaces the PowerMeter class in the original implementation.
    """
    
    def __init__(self, params=None, filename=None, user=None):
        """
        Initialize TimeTagger for coincidence counting.
        
        Args:
            params: Dictionary with TimeTagger settings
            filename: Path to config file (YAML)
            user: User name to load from config file
        """
        if TT is None:
            raise ImportError("TimeTagger library is required but not installed")
        
        # Default parameters
        self.channel_1 = None
        self.channel_2 = None
        self.clk_channel = None
        self.trigger_level_1 = None
        self.trigger_level_2 = None
        self.dead_time_1 = None  # ps
        self.dead_time_2 = None  # ps
        self.delay_1 = None  # ps
        self.delay_2 = None  # ps
        self.coincidence_window = None  # ps
        self.integration_time = None  # seconds
        self.tagger = None
        self.coincidence_measurement = None
        self.auto_delay = None
        
        # Load from config file if provided
        if filename and user:
            with open(filename, 'r') as yaml_file:
                settings = yaml.safe_load(yaml_file)
            
            if user in settings:
                # Load TimeTagger channel configuration
                if "TimeTagger" in settings[user]:
                    tt_config = settings[user]["TimeTagger"]
                    
                    if "AutoDelay" in tt_config:
                        self.auto_delay = bool(int(tt_config.get("AutoDelay",1)))
                    # Load channel settings
                    if "Channels" in tt_config:
                        channels = tt_config["Channels"]
                        # Get channels from config - use first two available channels for coincidences
                        available_channels = [ch for ch in channels.keys() if ch.startswith("Ch")]
                        if len(available_channels) >= 2:
                            ch1_name = available_channels[0]
                            ch2_name = available_channels[1]
                            
                            self.channel_1 = channels[ch1_name]["ChannelID"]
                            self.channel_2 = channels[ch2_name]["ChannelID"]
                            
                            self.trigger_level_1 = channels[ch1_name].get("TriggerLevel", 0.1)
                            self.trigger_level_2 = channels[ch2_name].get("TriggerLevel", 0.1)
                            
                            self.dead_time_1 = channels[ch1_name].get("Deadtime", 250000)
                            self.dead_time_2 = channels[ch2_name].get("Deadtime", 250000)
                            
                            self.delay_1 = channels[ch1_name].get("DelayTime", 0)
                            self.delay_2 = channels[ch2_name].get("DelayTime", 0)
                        
                        # Get clock channel
                        if "Clk" in channels:
                            self.clk_channel = channels["Clk"]["ChannelID"]
                    if "CoincidenceSettings" in tt_config:
                        coincsettings = tt_config["CoincidenceSettings"]
                        self.coincidence_window = coincsettings["coincidence_window"]
                # Load measurement configuration
                if "Measurement" in settings and "bases_to_measure" in settings["Measurement"]:
                    # Try to get coincidence window from measurement config
                    # This is application-specific, adjust as needed
                    pass
                
                # Get integration time from TimeTagger config if available
                if "TimeTagger" in settings[user]:
                    self.integration_time = settings[user]["TimeTagger"].get("DataAcquisitionTime", 1.0)
        
        # Load from params dict if provided (overrides config file)
        if params:
            self.channel_1 = params.get("channel_1", self.channel_1)
            self.channel_2 = params.get("channel_2", self.channel_2)
            self.clk_channel = params.get("clk_channel", self.clk_channel)
            self.trigger_level_1 = params.get("trigger_level_1", self.trigger_level_1)
            self.trigger_level_2 = params.get("trigger_level_2", self.trigger_level_2)
            self.dead_time_1 = params.get("dead_time_1", self.dead_time_1)
            self.dead_time_2 = params.get("dead_time_2", self.dead_time_2)
            self.delay_1 = params.get("delay_1", self.delay_1)
            self.delay_2 = params.get("delay_2", self.delay_2)
            self.coincidence_window = params.get("coincidence_window", self.coincidence_window)
            self.integration_time = params.get("integration_time", self.integration_time)
        
        # Validate required parameters
        if self.channel_1 is None or self.channel_2 is None:
            raise ValueError("channel_1 and channel_2 must be specified")
        
        # Initialize TimeTagger
        self.connect()
    
    def connect(self):
        """Initialize and configure the TimeTagger device."""
        try:
            # Create TimeTagger instance
            self.tagger = TT.createTimeTagger()
            print(f"TimeTagger connected: {self.tagger.getSerial()}")
            
            # Configure channel 1
            self.tagger.setTriggerLevel(self.channel_1, self.trigger_level_1)
            self.tagger.setDeadtime(self.channel_1, self.dead_time_1)
            self.tagger.setInputDelay(self.channel_1, self.delay_1)
            
            # Configure channel 2
            self.tagger.setTriggerLevel(self.channel_2, self.trigger_level_2)
            self.tagger.setDeadtime(self.channel_2, self.dead_time_2)
            self.tagger.setInputDelay(self.channel_2, self.delay_2)
            
            print(f"Channel {self.channel_1} configured: TriggerLevel={self.trigger_level_1}V, "
                  f"Deadtime={self.dead_time_1}ps, Delay={self.delay_1}ps")
            print(f"Channel {self.channel_2} configured: TriggerLevel={self.trigger_level_2}V, "
                  f"Deadtime={self.dead_time_2}ps, Delay={self.delay_2}ps")
            
            # Perform delay adjustment to maximize coincidences
            if self.auto_delay:
                self.adjust_delays_for_coincidences()
            
        except Exception as e:
            print(f"Failed to connect to TimeTagger: {e}")
            raise
    
    def adjust_delays_for_coincidences(self):
        """
        Adjust channel delays to maximize coincidences by measuring correlations.
        This follows the Swabian documentation example for delay adjustment.
        """
        print("\nAdjusting delays for coincidence detection...")
        
        # Reset delays to measure actual offset
        self.tagger.setInputDelay(self.channel_1, 0)
        self.tagger.setInputDelay(self.channel_2, 0)
        
        # Create Correlation measurement to find delay offset
        # Using wider binning to ensure we catch large offsets (±25 ns range)
        binwidth = 10  # 10 ps resolution (good balance of speed and precision)
        n_bins = 5000  # Cover ±25 ns range (wide enough for most setups)
        

        corr = TT.Correlation(
            self.tagger,
            self.channel_1,
            self.channel_2,
            binwidth=binwidth,
            n_bins=n_bins
        )
        
        # Acquire correlation data
        measurement_time = int(self.integration_time * 1e12)  # Convert to picoseconds
        corr.startFor(measurement_time, clear=True)
        corr.waitUntilFinished()
        
        # Get correlation data
        hist_t = corr.getIndex()
        hist_c = corr.getData()

        debug_plot = True
        if debug_plot:
            plt.plot(hist_t,hist_c)
            plt.xlabel('time (ps)')
            plt.ylabel('counts')
            plt.title('Before delay adjustment')
            #plt.xlim([-1000,5000])
            plt.savefig('before_delay_adjustment.png',dpi=300)
            plt.close()


        # Find the delay as the center of mass of the correlation peak
        if np.sum(hist_c) > 0:
            # delay_offset = int(np.sum(hist_t * hist_c) / np.sum(hist_c))
            delay_offset = hist_t[np.argmax(hist_c)]
            print(f"Measured delay offset (argmax): {delay_offset} ps")
            
            # Apply delay correction to channel 1 to bring signals into alignment
            # The delay is applied to channel_1 to compensate for the offset
            
            if delay_offset > 0:
                # in this case the first channel needs to be delayed
                print('offset is positive so channel 1 needs to be delayed')
                corrected_delay = self.delay_1 - delay_offset
                print('corrected_delay is',corrected_delay)
                self.tagger.setInputDelay(self.channel_1, corrected_delay)
                self.delay_1 = corrected_delay
            else:
                # in this case the second channel needs to be delayed
                print('offset is negative so channel 2 needs to be delayed')
                corrected_delay = self.delay_2 + delay_offset
                print('corrected_delay is',corrected_delay)
                self.tagger.setInputDelay(self.channel_2, corrected_delay)
                self.delay_2 = corrected_delay


            
            print(f"Applied delay correction: Channel {self.channel_1} delay set to {corrected_delay} ps")

            # Verify alignment with another quick measurement using fine binning
            corr_verify = TT.Correlation(
                self.tagger,
                self.channel_1,
                self.channel_2,
                binwidth=1,    # Fine 1 ps resolution for verification
                n_bins=2000    # ±500 ps window (sufficient after coarse correction)
            )
            corr_verify.startFor(int(self.integration_time*1e12), clear=True)
            corr_verify.waitUntilFinished()
            
            hist_t_v = corr_verify.getIndex()
            hist_c_v = corr_verify.getData()
            if debug_plot:
                plt.plot(hist_t_v,hist_c_v)
                plt.xlabel('time (ps)')
                plt.ylabel('counts')
                plt.title('After delay adjustment')
                plt.savefig('after_delay_adjustment.png',dpi=300)
                plt.close()
            if np.sum(hist_c_v) > 0:
                residual_offset_window_size = 600 #+/- 300 ps, to make sure we get the structure
                residual_offset_argmax = np.argmax(hist_c_v)
                residual_offset_slice_start = int(residual_offset_argmax - (residual_offset_window_size/2))
                if residual_offset_slice_start < 0:
                    print(">>> WARNING: Residual offset slice starts at an index < 0. Setting to 0.")
                    residual_offset_slice_start = 0
                residual_offset_slice_end = int(residual_offset_argmax + (residual_offset_window_size/2))
                if residual_offset_slice_end > np.size(hist_t_v):
                    print(">>> WARNING: Residual offset slice ends at an index > size(hist_t_v). Setting to size(hist_t_v).")
                    residual_offset_slice_end = np.size(hist_t_v)
                residual_offset_t_slice = hist_t_v[residual_offset_slice_start:residual_offset_slice_end]
                residual_offset_c_slice = hist_c_v[residual_offset_slice_start:residual_offset_slice_end]
                residual_offset = int(np.sum(residual_offset_t_slice*residual_offset_c_slice)/np.sum(residual_offset_c_slice))

                #residual_offset = int(np.sum(hist_t_v * hist_c_v) / np.sum(hist_c_v))
                print(f"Residual delay offset after correction: {residual_offset} ps")

                if residual_offset > 0:
                    # in this case the first channel needs to be delayed
                    print('Residual offset is positive so channel 1 needs to be delayed')
                    print('self.delay_1 was previously',self.delay_1)
                    corrected_residual_delay = self.delay_1 - residual_offset
                    print('corrected delay is',corrected_residual_delay)
                    self.tagger.setInputDelay(self.channel_1, corrected_residual_delay)
                    self.delay_1 = corrected_residual_delay
                else:
                    # in this case the second channel needs to be delayed
                    print('Residual offset is negative so channel 2 needs to be delayed')
                    print('self.delay_2 was previously',self.delay_2)
                    corrected_residual_delay = self.delay_2 - residual_offset
                    print('corrected delay is',corrected_residual_delay)
                    self.tagger.setInputDelay(self.channel_2, corrected_residual_delay)
                    self.delay_2 = corrected_residual_delay
        else:
            print("WARNING: No correlation signal detected. Check that signals are present on both channels.")
    
    def measure_power(self, N=1):
        """
        Measure coincidence rate (replaces power meter measurement).
        This method maintains the same interface as PowerMeter.measure_power()
        
        Args:
            N: Number of measurements to average (for compatibility)
            
        Returns:
            Average coincidence rate (counts/second) as a proxy for "power"
        """
        # Create Coincidence virtual channel
        # Coincidence expects: (tagger, channels_list, coincidenceWindow)
        coinc = TT.Coincidence(
            self.tagger,
            [self.channel_1, self.channel_2],
            self.coincidence_window
        )
        
        # Create Counter to measure coincidence rate
        counter = TT.Counter(
            self.tagger,
            [coinc.getChannel()],
            binwidth=int(self.integration_time * 1e12),  # Convert to ps
            n_values=1
        )
        
        # Start measurement
        counter.startFor(int(self.integration_time * 1e12), clear=True)
        counter.waitUntilFinished()
        
        # Get coincidence counts
        counts = counter.getData()[0]
        
        # Calculate rate (counts per second)
        rate = counts / self.integration_time
        
        return rate
    
    def measure_coincidences(self, integration_time=None):
        """
        Direct method to measure coincidence counts.
        
        Args:
            integration_time: Integration time in seconds (uses default if None)
            
        Returns:
            tuple: (coincidence_rate, total_counts)
        """
        if integration_time is None:
            integration_time = self.integration_time
        
        # Create Coincidence virtual channel
        # Coincidence expects: (tagger, channels_list, coincidenceWindow)
        coinc = TT.Coincidence(
            self.tagger,
            [self.channel_1, self.channel_2],
            self.coincidence_window
        )
        
        # Create Counter
        counter = TT.Counter(
            self.tagger,
            [coinc.getChannel()],
            binwidth=int(integration_time * 1e12),
            n_values=1
        )
        
        # Start measurement
        counter.startFor(int(integration_time * 1e12), clear=True)
        counter.waitUntilFinished()
        
        counts = counter.getData()[0]
        rate = counts / integration_time
        
        return rate, counts
    
    def disconnect(self):
        """Clean up TimeTagger resources."""
        if self.tagger is not None:
            TT.freeTimeTagger(self.tagger)
            print("TimeTagger disconnected.")
            self.tagger = None


class SHGController:
    def __init__(self, params=None, filename=None, user=None, com_port=None, ip_address=None, udp_port=None,
                 comm_type="auto", baudrate=9600, timeout=0.5, plotData=False,):
        """
        Initialize SHG Voltage Controller.

        Args:
            params: Dictionary with SHGController settings
            filename: Path to config file (YAML)
            user: User name to load from config file
            com_port: Serial port (overrides config file value)
            ip_address: IP address for UDP
            udp_port: UDP port number
            comm_type: "serial", "udp", or "auto" (auto-detect from config)
            baudrate: Baud rate (overrides config file value)
            timeout: Serial timeout (overrides config file value)
            plotData: If True, plot after scan (overrides config file value)
        """
        self.waveguides = []
        self.comm_type = comm_type
        
        # Load from filename if provided
        if filename:
            with open(filename, 'r') as yaml_file:
                settings = yaml.safe_load(yaml_file)
            self.user = None
            
            # Search for SHG config in specified user or iterate through all users
            search_users = [user] if user else ["Alice", "Bob", "Charlie"]
            
            for name in search_users:
                if name in settings and "SHG" in settings[name] and "SHGController" in settings[name]["SHG"]:
                    shg_params = settings[name]["SHG"]["SHGController"]

                    if "comm_type" in shg_params:
                        self.comm_type = shg_params.get("comm_type")
                    # Load from config, but allow explicit parameters to override
                    # Serial params
                    self.com_port = com_port if com_port is not None else shg_params.get("com_port")
                    self.baudrate = baudrate if baudrate != 9600 else shg_params.get("baudrate", baudrate)

                    # UDP params
                    self.ip_address = ip_address if ip_address else shg_params.get("ip_address")
                    self.udp_port = udp_port if udp_port else shg_params.get("udp_port", 8888)

                    # Auto-detect if not specified
                    if self.comm_type is None or comm_type == "auto":
                        if self.ip_address:
                            self.comm_type = "udp"
                        elif self.com_port:
                            self.comm_type = "serial"
                        else:
                            raise ValueError("Must specify either com_port (serial) or ip_address (UDP)")

                    self.timeout = timeout if timeout != 0.5 else shg_params.get("timeout", timeout)
                    self.plotData = plotData if plotData else shg_params.get("plotData", plotData)
                    
                    if "Wgs" in settings[name]["SHG"]:
                        for wg in settings[name]["SHG"]["Wgs"]:
                            self.waveguides.append(
                                self.WaveGuide(
                                    settings[name]["SHG"]["Wgs"][wg]["id"],
                                    settings[name]["SHG"]["Wgs"][wg]['min_temp'],
                                    settings[name]["SHG"]["Wgs"][wg]['max_temp'],
                                    settings[name]["SHG"]["Wgs"][wg]['curr_temp'],
                                    settings[name]["SHG"]["Wgs"][wg]['beta'],
                                    settings[name]["SHG"]["Wgs"][wg]['VsrcCh']))
                    break
        # Load from params dict if provided
        elif params:
            shg_params = params.get("SHGController", params)
            self.com_port = com_port if com_port is not None else shg_params.get("com_port")
            self.baudrate = baudrate if baudrate != 9600 else shg_params.get("baudrate", baudrate)
            self.timeout = timeout if timeout != 0.5 else shg_params.get("timeout", timeout)
            self.plotData = plotData if plotData else shg_params.get("plotData", plotData)
            
            if "Wgs" in params:
                for wg in params["Wgs"]:
                    self.waveguides.append(
                        self.WaveGuide(
                            params["Wgs"][wg]["id"],
                            params["Wgs"][wg]['min_temp'],
                            params["Wgs"][wg]['max_temp'],
                            params["Wgs"][wg]['curr_temp'],
                            params["Wgs"][wg]['beta'],
                            params["Wgs"][wg]['VsrcCh']))
        # Use provided parameters directly
        else:
            self.com_port = com_port
            self.baudrate = baudrate
            self.timeout = timeout
            self.plotData = plotData

        self.minvoltage = 0
        self.amplification = 1
        self.maxvoltage = 2.5
        self.device_connected = False
        self.device = None

        ### SHG params ###   
        self.Supportfunctions = SupportFunc()
        self.last_voltage = 0  # Start with 0V internally

        self.connect()

    def connect(self):
        if not self.device_connected or self.device==None: 
            print(f"SHG TEC Controller is not connected. Connecting via {self.comm_type.upper()}...")
            try:
                if self.comm_type == "serial":
                    self.device = serial.Serial(port=self.com_port, baudrate=self.baudrate, timeout=self.timeout)
                    self.device_connected = True
                    print(f"SHG TEC Controller connected via serial at {self.com_port}")
                
                elif self.comm_type == "udp":
                    self.device = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    self.device.settimeout(self.timeout)
                    self.device_address = (self.ip_address, self.udp_port)
                    self.device_connected = True
                    print(f"SHG TEC Controller connected via UDP at {self.ip_address}:{self.udp_port}")
                else:
                    raise ValueError(f"Unknown comm_type: {self.comm_type}")
                
                time.sleep(0.1)  # Give some time for the device to initialize
            except Exception as e:
                print(f"Failed to connect to SHG TEC Controller: {e}")
                self.device = None
        else:
            print("SHG TEC Controller is already connected.")
        return self.device

    def send_command(self, command, expect_response=True):
        """
        Send command over serial and optionally read the response.

        Parameters:
            command (str): The command string to send.
            expect_response (bool): If True, read response.

        Returns:
            str or None: Response string if expected, else None.
        """
        print(f"Command: {command}")
        
        try:
            if self.comm_type == "serial":
                self.device.write((command + '\n').encode())
                if expect_response:
                    response = self.device.readline().decode().strip()
                    print(f"Response: {response}")
                    return response
            elif self.comm_type == "udp":
                self.device.sendto((command+'\n').encode(), self.device_address)
                if expect_response:
                    data, _ = self.device.recvfrom(1024)
                    response = data.decode().strip()
                    print(f"Response: {response}")
                    return response
            return None

        except Exception as e:
            print(f"Communication error ({self.comm_type}): {e}")
            return None

    def SetTemperature(self, channel, temperature):
        command = f"SetT {channel} {temperature:.2f}"
        return self.send_command(command)
        #response = self.send_command(command)

    def SetImax(self, channel, current):
        command = f"SetImax {channel} {current:.3f}"
        return self.send_command(command)

    def ReadVoltage(self, channel):
        command = f"ReadVolt {channel}"
        response = self.send_command(command)
        try:
            return float(response)
        except (ValueError, TypeError):
            print("Invalid voltage response:", response)
            return None

    def ReadCurrent(self, channel):
        command = f"ReadCurr {channel}"
        response = self.send_command(command)
        try:
            return float(response)
        except (ValueError, TypeError):
            print("Invalid current response:", response)
            return None

    def SHGScan(self, measurement_inst, temp_range=(25, 60), step_size=0.5, max_SHG_temp=80, stabilization_time=5.0, channel=0):
        """
        Perform an SHG scan using TimeTagger coincidence counting.

        Args:
            measurement_inst: TimeTaggerCoincidenceCounter instance (replaces PowerMeter)
            temp_range: Tuple (start_temp, end_temp)
            step_size: temp step size for scan
            max_SHG_temp: Maximum allowed temp
            stabilization_time: Wait time after setting each temp
            channel: Channel to apply temp (default 0)

        Returns:
            temp_coinc_data: List of (temp, coincidence_rate) tuples
        """
        start_temp, end_temp = temp_range

        # Apply max temp limit
        if max_SHG_temp is not None:
            end_temp = min(end_temp, max_SHG_temp)
        
        if start_temp > end_temp:
            step_size = -step_size

        temps = np.arange(start_temp, end_temp, step_size)
        temp_coinc_data = []

        for temp in temps:
            # Set temperature
            self.SetTemperature(channel=channel, temperature=temp)
            time.sleep(stabilization_time)

            # Measure coincidence rate (this replaces power meter measurement)
            coincidence_rate = measurement_inst.measure_power()
            temp_coinc_data.append((temp, coincidence_rate))

            print(f"Temperature: {temp:.1f} °C, Coincidence Rate: {coincidence_rate.item():.1f} counts/s")

        # Plot if enabled
        if self.plotData:
            self.plot_temp_vs_coincidences(temp_coinc_data, figSaveName="SHG_TEC_scan_coincidences.png")

        return temp_coinc_data
    
    def plot_temp_vs_coincidences(self, temp_coinc_data, figSaveName=None):
        """Plot temperature vs coincidence rate."""
        temps, coinc_rates = zip(*temp_coinc_data)
        
        plt.figure(figsize=(10, 6))
        plt.plot(temps, coinc_rates, marker='o', linewidth=2, markersize=6)
        plt.title('Temperature vs Coincidence Rate', fontsize=14, fontweight='bold')
        plt.xlabel('Temperature (°C)', fontsize=12)
        plt.ylabel('Coincidence Rate (counts/s)', fontsize=12)
        plt.grid(True, alpha=0.3)
        
        # Mark the maximum
        max_idx = np.argmax(coinc_rates)
        max_temp = temps[max_idx]
        max_rate = coinc_rates[max_idx]
        plt.plot(max_temp, max_rate, 'r*', markersize=15, 
                label=f'Max: {max_rate.item():.1f} c/s @ {max_temp:.1f}°C')
        plt.legend()
        
        plt.tight_layout()
        
        if figSaveName is not None:
            plt.savefig(figSaveName, dpi=300, bbox_inches='tight')
            print(f"Saved Temperature-Coincidence plot to: {figSaveName}")
            plt.close()
        else:
            plt.show()
    
    def disconnect(self):
        if self.device:
            if self.comm_type == "serial":
                if self.device.is_open:
                    self.device.close()
            elif self.comm_type == "udp":
                self.device.close()
            print("SHG TEC Controller disconnected.")
            self.device_connected = False
            
    class WaveGuide:
        def __init__(self, id, min_temp, max_temp, curr_temp, beta, VsrcCh):
            self.id = id
            self.min_temp = min_temp
            self.max_temp = max_temp
            self.curr_temp = curr_temp
            self.beta = beta
            self.VsrcCh = VsrcCh


if __name__ == "__main__":
    
    # ===== Configuration Settings =====
    use_configfile = True  # Set to True to load from config file, False to use custom parameters
    
    if use_configfile:
        # Load from config file
        config_filename = "config_SPDCScanTEC_TimeTagger.yaml"
        user_name = "Alice_TEC"  # User whose settings to load
        
        # Initialize TimeTagger coincidence counter from config
        timetagger_counter = TimeTaggerCoincidenceCounter(
            filename=config_filename,
            user=user_name
        )
        
        # Initialize SHG controller from config
        shg_controller = SHGController(
            filename=config_filename,
            user=user_name
        )
        
    else:
        # Use custom parameters directly
        
        # TimeTagger parameters
        timetagger_params = {
            "channel_1": 2,  # First channel for coincidences
            "channel_2": 5,  # Second channel for coincidences
            "clk_channel": 7,  # Clock channel (optional)
            "trigger_level_1": 0.1,  # Volts
            "trigger_level_2": 0.1,  # Volts
            "dead_time_1": 250000,  # picoseconds
            "dead_time_2": 250000,  # picoseconds
            "delay_1": 0,  # picoseconds (initial guess)
            "delay_2": 0,  # picoseconds (initial guess)
            "coincidence_window": 1000,  # picoseconds
            "integration_time": 1.0,  # seconds
        }
        
        timetagger_counter = TimeTaggerCoincidenceCounter(params=timetagger_params)
        
        # SHG controller parameters
        shg_settings = {
            "params": {
                "SHGController": {
                    "com_port": "/dev/ttyACM0",
                    "baudrate": 9600,
                    "timeout": 0.5,
                    "plotData": True,
                },
                "Wgs": {
                    "Wg1": {
                        "VsrcCh": 0,
                        "beta": 3450,
                        "curr_temp": 44.5,
                        "id": 3822991,
                        "max_temp": 70,
                        "min_temp": 20,
                    },
                    "Wg2": {
                        "VsrcCh": 1,
                        "beta": 3450,
                        "curr_temp": 44.5,
                        "id": 3822990,
                        "max_temp": 70,
                        "min_temp": 20,
                    },
                },
            }
        }
        
        shg_controller = SHGController(**shg_settings)
    
    shg_controller.SetTemperature(channel=shg_controller.waveguides[0].VsrcCh,
                                  temperature=43.5)

    if False:
        # ===== Run the TEC Temperature Scan =====
        print("\n" + "="*60)
        print("Starting SHG TEC Temperature Scan with TimeTagger")
        print("="*60 + "\n")
        
        # Select which waveguide to optimize
        #wg1 = shg_controller.waveguides[0]
        wg2 = shg_controller.waveguides[0]
        
        # Choose which waveguide channel to scan (e.g., wg2 for CW entanglement)
        scan_channel = wg2.VsrcCh
        
        # Run the scan
        temp_coinc_data = shg_controller.SHGScan(
            measurement_inst=timetagger_counter,
            temp_range=(40, 70),  # Temperature range to scan
            channel=scan_channel,
            step_size=0.5,  # Temperature steps in °C
            max_SHG_temp=80,  # Maximum safety temperature
            stabilization_time=10.0  # Wait time after each temperature change
        )
        
        # Find optimal temperature
        temps, rates = zip(*temp_coinc_data)
        optimal_idx = np.argmax(rates)
        optimal_temp = temps[optimal_idx]
        optimal_rate = rates[optimal_idx]
        
        print("\n" + "="*60)
        print(f"Scan Complete!")
        print(f"Optimal Temperature: {optimal_temp:.2f} °C")
        print(f"Maximum Coincidence Rate: {optimal_rate.item():.1f} counts/s")
        print("="*60 + "\n")
        
        # Set to optimal temperature
        user_input = input(f"Set TEC to optimal temperature ({optimal_temp:.2f} °C)? (y/n): ")
        if user_input.lower() == 'y':
            shg_controller.SetTemperature(channel=scan_channel, temperature=optimal_temp)
            print(f"TEC set to {optimal_temp:.2f} °C")
        
# Cleanup
timetagger_counter.disconnect()
shg_controller.disconnect()
        
print("\nScan complete and devices disconnected.")
