#!/usr/bin/env python3
"""
Minimal test script to verify UDP communication with TEC controller.
This sends simple commands and verifies responses.
"""

import socket
import time
import yaml

class TECControllerUDP:
    def __init__(self, ip_addr, port, timeout=2.0):
        """
        Initialize UDP connection to TEC controller.
        
        Args:
            ip_addr: IP address of the TEC controller (e.g., "192.168.1.178")
            port: UDP port number (e.g., 8888)
            timeout: Socket timeout in seconds
        """
        self.ip_addr = ip_addr
        self.port = port
        self.timeout = timeout
        
        # Create UDP socket
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(self.timeout)
        
        print(f"Initialized UDP connection to {self.ip_addr}:{self.port}")
    
    def send_command(self, command, expect_response=True):
        """
        Send a command via UDP and optionally wait for response.
        
        Args:
            command: Command string to send (newline will be added automatically)
            expect_response: Whether to wait for and return a response
            
        Returns:
            Response string if expect_response=True, None otherwise
        """
        # Add newline if not present
        if not command.endswith('\n'):
            command += '\n'
        
        try:
            # Send command
            self.sock.sendto(command.encode(), (self.ip_addr, self.port))
            print(f"Sent: {command.strip()}")
            
            if expect_response:
                # Wait for response
                data, server = self.sock.recvfrom(1024)
                response = data.decode().strip()
                print(f"Received: {response}")
                return response
            
        except socket.timeout:
            print("Error: No response received (timeout)")
            return None
        except Exception as e:
            print(f"Error: {e}")
            return None
    
    def test_help(self):
        """Send 'help' command to see available commands."""
        print("\n--- Testing 'help' command ---")
        return self.send_command("help")
    
    def read_voltage(self, channel):
        """Read voltage from specified channel."""
        print(f"\n--- Reading voltage from channel {channel} ---")
        response = self.send_command(f"ReadVolt {channel}")
        if response and response.startswith('-'):
            print(f"Error response: {response}")
            return None
        try:
            return float(response)
        except (ValueError, TypeError):
            print(f"Could not parse voltage from: {response}")
            return None
    
    def read_current(self, channel):
        """Read current from specified channel."""
        print(f"\n--- Reading current from channel {channel} ---")
        response = self.send_command(f"ReadCurr {channel}")
        if response and response.startswith('-'):
            print(f"Error response: {response}")
            return None
        try:
            return float(response)
        except (ValueError, TypeError):
            print(f"Could not parse current from: {response}")
            return None
    
    def set_temperature(self, channel, temperature):
        """Set temperature on specified channel."""
        print(f"\n--- Setting temperature {temperature}°C on channel {channel} ---")
        response = self.send_command(f"SetT {channel} {temperature}")
        if response == "+ok":
            print("Success!")
            return True
        else:
            print(f"Command may have failed. Response: {response}")
            return False
    
    def close(self):
        """Close the UDP socket."""
        self.sock.close()
        print("\nSocket closed.")


def main():
    """Main test function - performs a simple hello world communication test."""
    
    # Option 1: Load from config file
    USE_CONFIG = True  # Set to False to use hardcoded values
    
    if USE_CONFIG:
        with open('test_config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        ip_addr = config['Charlie']['SHGController']['ip_addr']
        port = config['Charlie']['SHGController']['target_port']
        timeout = config['Charlie']['SHGController']['timeout']
    else:
        # Option 2: Hardcoded values
        ip_addr = "192.168.1.178"
        port = 8888
        timeout = 2.0
    
    print("=" * 60)
    print("TEC Controller UDP Communication Test")
    print("=" * 60)
    print(f"Target: {ip_addr}:{port}")
    print(f"Timeout: {timeout}s")
    print("=" * 60)
    
    # Create controller instance
    controller = TECControllerUDP(ip_addr, port, timeout)
    
    # Test 1: Help command (should list available commands)
    controller.test_help()
    time.sleep(0.5)
    
    # Test 2: Read voltage from channel 0
    voltage = controller.read_voltage(0)
    if voltage is not None:
        print(f"Channel 0 voltage: {voltage:.3f} V")
    time.sleep(0.5)
    
    # Test 3: Read current from channel 0
    current = controller.read_current(0)
    if current is not None:
        print(f"Channel 0 current: {current:.3f} A")
    time.sleep(0.5)
    
    # Test 4: Read voltage from channel 1
    voltage = controller.read_voltage(1)
    if voltage is not None:
        print(f"Channel 1 voltage: {voltage:.3f} V")
    
    print("\n" + "=" * 60)
    print("Test complete!")
    print("=" * 60)
    
    # Close connection
    controller.close()


if __name__ == "__main__":
    main()
