"""
Brother Speedio C00 Ethernet Driver (Port 10000)
================================================

SUMMARY & CHALLENGES
--------------------
Communicating with the Brother C00 Controller via Port 10000 (NC Port) proved to be 
significantly more complex than the standard "Protocol Type 2" documentation suggests.
The primary challenges and "Gotchas" discovered during reverse-engineering were:

1. THE "MODULO 16" CHECKSUM (The Missing Manual Info):
   - Standard Brother documentation specifies a Checksum calculated as "Sum of bytes % 256" (Hex output).
   - REALITY: This specific firmware/dialect uses "Sum of bytes % 16" formatted as a 2-digit Decimal.
   - This was the root cause of timeouts when "Checksum" was enabled on the machine.

2. HOST IP BINDING (Virtual Adapter Conflict):
   - The C00 controller (via the CMPR1.NC parameter file) maintains a whitelist of "Host IPs".
   - If the PC has Docker/VirtualBox adapters, Windows often routes traffic via the wrong interface.
   - The machine sees the packet coming from an unknown IP and silently ignores it.
   - SOLUTION: The socket must explicitly `bind()` to the physical WiFi/Ethernet IP allowed in the machine settings.

3. STRICT PACKET PADDING:
   - The protocol is fixed-width. Fields like 'Function' (4 bytes) and 'Message' (8 bytes) 
     MUST be padded with spaces if unused.
   - Sending `BDX0` vs `BDX0  ` causes an Error 02 (Format Error).

4. SECURITY & LOGIN:
   - If Machine Parameter `D001` (Restrict Ethernet Access) is set to 1, the machine rejects all 
     READ/WRITE commands until a Login is performed.
   - The `CLN` (Check Login) command works to unlock this session.

REQUIRED MACHINE PARAMETERS (C00 CONTROL PANEL)
-----------------------------------------------
Navigate to: Data Bank -> User Parameters -> Communication Parameters -> Ethernet
Ensure these settings are active:

1. Port No:         10000
2. Protocol:        (Fixed to Type 2 / ASCII by system)
3. Header:          ON  (Enables the % framing)
4. Checksum:        ON  (Enables validity checks)
5. End Code:        CR, LF (\r\n)
6. Restrict Access: OFF (Preferred) or ON (Requires .login() call)

"""

import socket
import time

class BrotherSpeedioDriver:
    def __init__(self, machine_ip, local_ip, port=10000, timeout=3.0):
        """
        Initialize the driver.
        :param machine_ip: IP Address of the Speedio (e.g., '192.168.86.202')
        :param local_ip:   Your PC's Physical IP (e.g., '192.168.86.51') to force correct routing.
        :param port:       10000 for NC Data (Reading BDX, Tools, etc.)
        """
        self.machine_ip = machine_ip
        self.local_ip = local_ip
        self.port = port
        self.timeout = timeout
        self.sock = None

    def _compute_checksum_mod16(self, data_str):
        """
        CUSTOM ALGORITHM: Sum of ASCII bytes % 16.
        Returns 2-digit decimal string (e.g., '05', '14').
        This deviates from standard Mod-256 Hex checksums found in manuals.
        """
        total_sum = sum(data_str.encode('ascii'))
        checksum_val = total_sum % 16
        return f"{checksum_val:02d}"

    def _connect(self):
        """
        Creates a socket and BINDs it to the local_ip to ensure traffic 
        originates from the Trusted Host IP defined in the CNC's config.
        """
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            
            # CRITICAL FIX: Bind to specific interface to bypass Docker/VM adapters
            self.sock.bind((self.local_ip, 0)) 
            
            self.sock.connect((self.machine_ip, self.port))
            return True
        except Exception as e:
            print(f"[Driver] Connection Error: {e}")
            self._close()
            return False

    def _close(self):
        if self.sock:
            try:
                self.sock.close()
            except:
                pass
            self.sock = None

    def send_command(self, cmd_type, func, msg, reserve="  "):
        """
        Constructs and sends a fully framed Brother Packet with Mod-16 Checksum.
        
        Packet Structure:
        % (Start)
        C (Identifier)
        CMD (3 bytes, e.g., 'RED')
        FUNC (4 bytes, e.g., 'PLCD')
        MSG (8 bytes, e.g., 'BDX000  ')
        RES (2 bytes, usually spaces)
        \r\n (Terminator)
        CHECKSUM (2 bytes, Mod 16)
        % (End)
        """
        # 1. Format Fields (Left-aligned, space padded)
        cmd_str  = f"{cmd_type:<3}"[:3]
        func_str = f"{func:<4}"[:4]
        msg_str  = f"{msg:<8}"[:8]
        res_str  = f"{reserve:<2}"[:2]

        # 2. Build Header Body
        header_body = f"C{cmd_str}{func_str}{msg_str}{res_str}"

        # 3. Calculate Checksum
        # Logic: Calculate on (Header + \r). Exclude the leading %.
        payload_for_math = header_body + "\r"
        chk = self._compute_checksum_mod16(payload_for_math)

        # 4. Assemble Final Frame
        full_packet = f"%{header_body}\r\n{chk}%"

        # 5. Send
        if not self.sock:
            if not self._connect(): return None

        try:
            # print(f"[Tx] {repr(full_packet)}") # Debugging
            self.sock.sendall(full_packet.encode('ascii'))
            
            response = self.sock.recv(1024)
            if not response:
                print("[Driver] Socket closed remotely.")
                self._close()
                return None
            
            # 6. Basic Validation
            resp_str = response.decode('ascii', errors='ignore').strip()
            # print(f"[Rx] {resp_str}") # Debugging
            
            return resp_str

        except socket.timeout:
            print(f"[Driver] Timeout waiting for response to {cmd_type}")
            self._close()
            return None
        except Exception as e:
            print(f"[Driver] IO Error: {e}")
            self._close()
            return None

    def login(self):
        """
        Performs a 'CLN' (Check Login) handshake.
        Required if 'Restrict Ethernet Access' is ON.
        """
        print("--- Performing Login Handshake ---")
        # 'CLN' is a command that typically takes no args, but we preserve framing.
        resp = self.send_command("CLN", "", "", "00")
        
        if resp and "00" in resp: # '00' or '02' often indicates accepted handshake
            print("[Login] Access Granted.")
            return True
        else:
            print(f"[Login] Failed or Unexpected Response: {resp}")
            return False

    def read_bdx(self, register_idx):
        """
        Helper to read a BDX register (Global PLC Data).
        Example: read_bdx(0) -> Reads BDX000
        """
        addr_str = f"BDX{register_idx}" # Will be padded to 8 chars by send_command
        
        resp = self.send_command("RED", "PLCD", addr_str)
        
        if resp:
            # Response Format: %RREDPLCDBDX000  30\r\n14%
            # We need to extract the value.
            # Strategy: The value is often embedded in the 'Reserve' field or follows it.
            # Given your tests, '30' might be the value or status.
            return resp
        return None

    def close(self):
        self._close()

# =========================================
# EXAMPLE USAGE
# =========================================
if __name__ == "__main__":
    # CONFIGURATION
    SPEEDIO_IP = "192.168.86.202"
    MY_PC_IP   = "192.168.86.51"   # Must match the IP allowed in CMPR1.NC
    
    driver = BrotherSpeedioDriver(SPEEDIO_IP, MY_PC_IP)

    try:
        # 1. Login (Optional depending on D001 setting, but safe to do)
        driver.login()

        # 2. Read Spindle Load (Example: BDX 000)
        # Check your scan_registers.py for the actual mapping
        print("\n--- Reading Data ---")
        val = driver.read_bdx(0)
        print(f"BDX000 Raw Response: {val}")

    finally:
        driver.close()
