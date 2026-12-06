import socket
import time
import json
import sys

# Speedio Configuration
SPEEDIO_IP = "127.0.0.1"
SPEEDIO_PORT = 9090 # Backend acts as proxy/simulator, but for raw scan we might want direct if possible. 
# Actually, the user's backend is running on 9090. If I want to scan the machine REAL registers, I need to connect to the machine.
# But the machine is at the USER'S location. The backend at 9090 is the python script I wrote!
# Wait, connection_manager connects to the machine. 
# If the backend is running, I cannot bind to the port.
# I should probably stop the backend or use a different port if I'm running this script standalone?
# Or I can use the backend's connection? No, backend is for UI.
# I should assume the backend is STOPPED or I will fail to bind if I try to be the server?
# Wait, the Speedio is the SERVER. My script is the CLIENT. Multiple clients can connect?
# Usually Speedio only allows ONE connection.
# So I must ask the user to STOP the main backend before running this.

SPEEDIO_IP = "192.168.86.202" 
# Check main.py or connection_manager.py for the IP used.
# main.py/connection_manager.py uses "192.168.110.11" usually?
# Let's check connection_manager.py again.

def get_config_ip():
    return "192.168.1.11" # Placeholder, I will check the file.

CMD_HEADER = "%C"
CMD_FOOTER = "%"

def calculate_checksum(command_body):
    """
    Calculates checksum: Sum of bytes (excluding initial %) % 16.
    Returns 2-digit decimal (00-15).
    """
    total = sum(ord(c) for c in command_body)
    return f"{total % 16:02d}"

def send_command(sock, command_str):
    try:
        # Command Structure: % Body \r\n Checksum %
        # Checksum is calculated on (Body + \r)
        
        # command_str e.g. "CRED PLCD BDX  0000  "
        payload_for_checksum = command_str + "\r"
        checksum = calculate_checksum(payload_for_checksum)
        
        # Full packet: % Body \r \n Checksum %
        # full_command = f"%{payload_for_checksum}\n{checksum}%"
        full_command = f"%{payload_for_checksum}\r\n{checksum}%" # Try CR LF for packet terminator too if needed, but \n worked before? 
        # Actually manual says "Header LF ... LF Footer".
        # My code uses \n which is LF.
        # Let's keep using what worked for connection_manager or what I had.
        # But importantly, SILENCE output.
        
        # print(f"TX: {repr(full_command)}")
        sock.sendall(full_command.encode('ascii'))
        
        response = sock.recv(4096)
        # print(f"RX: {repr(response)}")
        return response.decode('ascii', errors='ignore').strip()
    except Exception as e:
        return f"Error: {e}"

def parse_monitor_response(response, register_type):
    # Response: %Header\r\nValue\r\nChecksum% OR %Header Value\r\n...
    # The output log showed: RX: b'%RREDPLCDBDX0000 30\r\n14%'
    try:
        if not response.startswith("%"): return None
        
        # Split into main content and checksum part
        # Remove start %
        clean_resp = response[1:] 
        # Remove end % if present
        if clean_resp.endswith("%"): 
            clean_resp = clean_resp[:-1]
            
        parts = clean_resp.split("\r\n")
        
        # Extract values
        vals = []
        for part in parts:
            # Pattern: "RREDPLCDBDX0000 30"
            # It seems the value returned "30" might be the ASCII code for '0'? (0x30 = '0')
            # OR it is just the value 30?
            # If every single register is 30, it's suspicious.
            # Let's assume it IS the value.
            
            tokens = part.strip().split()
            for t in tokens:
                # Filter out the echoed header parts
                if "RED" in t or "PLC" in t or "BDX" in t: continue
                if register_type in t and len(t) > len(register_type): continue # e.g. BDX0000
                
                # Check for value
                try: 
                    # If it's hex string like "0F"?
                    # Manual says decimal for BDX, hex for X/Y.
                    if register_type in ["X", "Y"]:
                        val = int(t, 16)
                    else:
                        val = int(t)
                        
                    # CRITICAL: If ALL values are 30, and 30 is hex for '0', maybe we are parsing raw bytes as string?
                    # The response was b'... 30 ...'.
                    # If the machine sends character '0', it is byte 0x30.
                    # My sock.recv returns bytes. decode('ascii') turns logic 0x30 into string "0".
                    # So if I see string "30", it means the machine sent bytes 0x33, 0x30 ("30").
                    # So value IS 30.
                    # Why would everything be 30?
                    # Maybe it is state "30"?
                    
                    vals.append(val)
                except: 
                    pass
        return vals
    except:
        return None

def scan_bdx(sock, start, count):
    # Use CRED PLCR BDX start count
    # Command: CRED PLCR BDX_ nnnn cccc
    # Note: BDX is 3 chars. Format is k1k2k3k4 (4 chars). So "BDX " (space padded).
    # nnnn = number (0 padded 4 chars?) Manual says decimal. 
    # connection_manager uses: f"CRED PLCD BDX  {num}  " (individual)
    # Range read: CRED PLCR BDX  {start} {count}
    
    cmd_type = "CRED PLCR BDX "
    # Start: 4 digit decimal? Manual says n1n2n3n4 is number.
    # Count: 4 digit?
    # Let's try formatting carefully.
    
    cmd = f"CRED PLCR BDX  {start:04d} {count:04d}  " # 4 digit num? 
    # Manual: "n1n2n3n4...No." "DataSize...4 bytes"
    # Actually, PLCR takes "k1k2k3k4 n1 n2 n3 n4" then "DataSize" in BODY.
    # Wait, PLCR (Range Read) command header has Signal Type and Start Number.
    # Command DATA has Size.
    
    # Header: % C R E D P L C R B D X   {start:04d}   
    # Data: {size:04d}
    
    header_payload = f"CRED PLCR BDX  {start:04d}  " 
    body_payload = f"{count:04d}" # Size
    
    # Construct full packet
    # The checksum covers Header + LF + Data + LF ?
    # Manual says: "Command header ... Command data ... Header LF Data size LF Footer"
    # Protocol Type 2 is complex.
    # My connection_manager uses INDIVIDUAL READ (PLCD) mostly.
    
    # Let's stick to INDIVIDUAL polling loop for simplicity if range is hard to format correctly without testing.
    # Or use PLCD loop.
    
    results = {}
    for i in range(start, start+count):
        # Format for Protocol (e.g. BDX0000) - NO SPACE between type and number if type is 3 chars?
        # connection_manager line 191: arg_str = f"{dev_type}{dev_num:04d}"
        # e.g. "BDX0000"
        # Wait, dev_type for BDX is 3 chars. "BDX". "0000" is 4 chars. Total 7.
        # send_command pads to 8 chars?
        # connection_manager line 83: arg_padded = f"{arg:<8}"[:8]
        # So "BDX0000 " (8 chars).
        
        # My script was doing "BDX  0   " which is invalid format probably.
        
        # Correct format: "BDX0000 "
        addr_str = f"{i:04d}" # 0000
        arg_str = f"BDX{addr_str}" # BDX0000
        arg_padded = f"{arg_str:<8}"[:8] # "BDX0000 "
        
        cmd = f"CREDPLCD{arg_padded}  "
        
        resp = send_command(sock, cmd)
        vals = parse_monitor_response(resp, "BDX")
        if vals:
             results[i] = vals[0]
        # time.sleep(0.01) # fast poll
    return results

def main():
    print("Connecting to Speedio...")
    host = "192.168.86.202"
    port = 10000
    
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect((host, port))
        print("Connected!")
    except Exception as e:
        print(f"Failed to connect: {e}")
        return

    print("Scanning BDX, X, and D registers...")
    
    # helper for scanning range
    def scan_range(type_str, count):
        res = {}
        for i in range(count):
            # Format: TYPE + 0000ish??
            # X is hex? "X000" to "X3FF" ?
            # Manual lists X/Y as HEXADECIMAL 000 to 3FF.
            # BDX is DECIMAL.
            # D is DECIMAL.
            
            if type_str in ["X", "Y"]:
                # Hex formatting
                # But connection_manager might treat all simply?
                # Manual says "X : External input 000 to 3FF (hexadecimals)"
                # "BDX : Internal input (word) 0 to 303 (decimals)"
                
                # Protocol expects n1n2n3n4.
                # If Hex, "0000" to "03FF". 
                addr_str = f"{i:04X}" # Hex
            else:
                 addr_str = f"{i:04d}" # Decimal
                 
            # Format Payload: "X0000" (5 chars) -> Padded to 8? "X0000   "
            arg_str = f"{type_str}{addr_str}"
            arg_padded = f"{arg_str:<8}"[:8]
            
            cmd = f"CREDPLCD{arg_padded}  "
            resp = send_command(s, cmd)
            vals = parse_monitor_response(resp, type_str)
            if vals:
                 res[f"{type_str}{addr_str}"] = vals[0]
        return res

    baseline = {}
    print("Baseline Scanning...")
    baseline.update(scan_range("BDX", 200)) # Decimal 0-200
    baseline.update(scan_range("X", 512)) # Hex 0-200 (covers 0-512 dec)
    baseline.update(scan_range("D", 50)) # Decimal 0-50
    # Also Y?
    
    print(f"Baseline scanned: {len(baseline)} registers found.")
    # Print non-zero baseline values for verification
    print("Non-zero baseline values:")
    for k, v in baseline.items():
        if v != 0 and v != 30: # If 30 was '0', print anything else check
             print(f"{k}: {v}")
    
    print("\n--- MONITOR MODE ---")
    print("Please perform actions on the machine (Open Door, Change Override, etc.)")
    print("I will print any changes.")
    print("Press Ctrl+C to stop.")
    
    try:
        while True:
            # Poll all
            current = {}
            current.update(scan_range("BDX", 200))
            current.update(scan_range("X", 512))
            current.update(scan_range("D", 50))
            
            for k, v in current.items():
                if k in baseline:
                    # Ignore '30' -> '30' "change" if it was constant?
                    if baseline[k] != v:
                        print(f"CHANGE: {k} : {baseline[k]} -> {v}")
                        baseline[k] = v
                else:
                    print(f"NEW: {k} : {v}")
                    baseline[k] = v
            time.sleep(0.1) # Fast poll
            
    except KeyboardInterrupt:
        print("Stopping.")
    except Exception as e:
        print(f"\nCRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if 's' in locals() and s:
            s.close()
        input("Press Enter to close window...")

if __name__ == "__main__":
    main()
