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
        Sum of bytes from AFTER % to character before footer LF (including CR).
        Modulo 16.
        """
        total_sum = sum(data_bytes)
        checksum_val = total_sum % 16
        return f"{checksum_val:02d}"

    def send_command(self, cmd_type, function="", message="", data=""):
        """
        Packet Structure:
        Header + Data + CR + LF + Checksum(2) + %
        
        Checksum Calculation:
        Sum(Header[1:] + Data + CR) % 16
        """
        if not self.sock:
            logger.error("Not connected")
            return None

        # 1. Build Header
        cmd_type = f"{cmd_type:<3}"[:3]
        function = f"{function:<4}"[:4]
        message = f"{message:<8}"[:8]
        reserve = "  " # 2 spaces

        header = f"%C{cmd_type}{function}{message}{reserve}"
        
        # 2. Build Payload for Checksum (Exclude %, Include CR)
        # Header starts with %. We skip it for checksum.
        payload_checksum_str = header[1:]
        if data:
            payload_checksum_str += data
            
        payload_checksum_str += "\r" # Include CR
            
        payload_bytes = payload_checksum_str.encode('ascii')
        
        # 3. Compute Checksum
        checksum_str = self.compute_checksum(payload_bytes)

        # 4. Construct Final Packet
        # Transmission includes the full header
        payload_transmit = header
        if data:
            payload_transmit += data
        payload_transmit += "\r"
        
        # Footer: LF ss %
        footer = f"\n{checksum_str}%"
        
        full_packet = payload_transmit + footer
        
        logger.debug(f"Sending Packet: {repr(full_packet)}")
        
        try:
            self.sock.sendall(full_packet.encode('ascii'))
            return self.receive_response()
        except Exception as e:
            logger.error(f"Send failed: {e}")
            return None
        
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
                # We still return the response so the caller can check
            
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
        """
        # cmd: RED, func: DATE
        return self.send_command("RED", "DATE")

if __name__ == "__main__":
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
