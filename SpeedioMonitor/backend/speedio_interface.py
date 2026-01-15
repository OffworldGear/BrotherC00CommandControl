import socket
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("SpeedioInterface")

class SpeedioInterface:
    def __init__(self, ip_address, port=10000, timeout=5):
        self.ip_address = ip_address
        self.port = port
        self.timeout = timeout
        self.sock = None

    def connect(self):
        """Establishes a TCP connection to the machine."""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.ip_address, self.port))
            logger.info(f"Connected to {self.ip_address}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            self.sock = None
            return False

    def disconnect(self):
        """Closes the TCP connection."""
        if self.sock:
            try:
                self.sock.close()
            except Exception as e:
                logger.error(f"Error closing socket: {e}")
            finally:
                self.sock = None
                logger.info("Disconnected")

    def compute_checksum(self, data_bytes):
        """
        Calculates checksum according to Protocol Type 2:
        Sum of all bytes (from header % to character before footer LF)
        Modulo 16, formatted as 2-digit decimal.
        """
        total_sum = sum(data_bytes)
        checksum_val = total_sum % 16
        return f"{checksum_val:02d}"

    def send_command(self, cmd_type, function="", message="", data=""):
        """
        Sends a command formatted for Protocol Type 2.
        
        Header (19 bytes):
        % i1 c1 c2 c3 f1 f2 f3 f4 s1 s2 s3 s4 s5 s6 s7 s8 r1 r2
        % : Start
        i1: Identifier ('C')
        c : Command type (3 chars)
        f : Function (4 chars)
        s : Message (8 chars)
        r : Reserve/Completion (2 chars, usually space for commands)
        
        Data: Arbitrary string ending with LF (automatically handled if data provided)
        
        Footer (4 bytes):
        LF ss %
        """
        if not self.sock:
            logger.error("Not connected")
            return None

        # 1. Build Header
        # Ensure correct lengths
        cmd_type = f"{cmd_type:<3}"[:3]
        function = f"{function:<4}"[:4]
        message = f"{message:<8}"[:8]
        reserve = "  " # 2 spaces

        header = f"%C{cmd_type}{function}{message}{reserve}"
        
        # 2. Build Data Section (if any)
        # Checksum calculation includes the header and data (up to before footer LF)
        # Based on manual: "calculated by adding all values from % in the header to the character before LF in the footer"
        # Wait, usually footer starts with LF. So it includes the data.

        # Construct payload for checksum calculation
        payload = header
        if data:
            payload += data
            # Data usually implies LF is NOT included in checksum? 
            # Manual: "until 'LF' of the footer appears is defined as the data portion."
            # Manual Checksum: "adding all values from % in the header to the character before LF in the footer"
            # So if we have data: header + data
            # Then Footer: LF ss %
            # Checksum covers: header + data
        
        payload_bytes = payload.encode('ascii') # Protocol uses ASCII/ISO
        
        # 3. Compute Checksum
        checksum_str = self.compute_checksum(payload_bytes)
        
        # 4. Construct Final Packet
        # Footer: LF ss %
        # LF is \x0A
        footer = f"\n{checksum_str}%"
        
        full_packet = payload + footer
        
        logger.debug(f"Sending Packet: {repr(full_packet)}")
        
        try:
            self.sock.sendall(full_packet.encode('ascii'))
            return self.receive_response()
        except Exception as e:
            logger.error(f"Send failed: {e}")
            return None

    def receive_response(self):
        """Receives and parses the response."""
        if not self.sock:
            return None

        try:
            # Read everything until we find the footer end '%'
            # This is a simple implementation; robust one would buffer.
            # Max buffer size typically small for these responses.
            response_data = b""
            while True:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
                response_data += chunk
                if response_data.endswith(b"%"):
                    break
            
            logger.debug(f"Received Raw: {response_data}")
            
            try:
                decoded_response = response_data.decode('ascii')
            except UnicodeDecodeError:
                decoded_response = response_data.decode('ascii', errors='ignore')
                logger.warning("Response contained non-ASCII characters")

            # Parse Header (first 19 bytes)
            if len(decoded_response) < 23: # 19 header + 4 footer min
                logger.error("Response too short")
                return None
                
            header = decoded_response[:19]
            # Check for error code in r1 r2 (last 2 bytes of header)
            completion_code = header[17:19]
            
            if completion_code != "00":
                logger.error(f"Command returned error code: {completion_code}")
                # We still return the response so the caller can handle the error code
            
            return decoded_response

        except socket.timeout:
            logger.error("Receive timeout")
            return None
        except Exception as e:
            logger.error(f"Receive error: {e}")
            return None

    def get_date(self):
        """
        Sends the CRED DATE command.
        Command Header: % C R E D D A T E [spaces...]
        """
        # cmd: RED, func: DATE
        return self.send_command("RED", "DATE")

if __name__ == "__main__":
    # Self-test if run directly with an IP
    import sys
    if len(sys.argv) > 1:
        ip = sys.argv[1]
        si = SpeedioInterface(ip)
        if si.connect():
            resp = si.get_date()
            print(f"Date Response: {repr(resp)}")
            si.disconnect()
    else:
        print("Usage: python speedio_interface.py <ip_address>")
