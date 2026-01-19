import socket
import time
import os
import sys

# ==========================================
# CONFIGURATION
# ==========================================
MACHINE_IP = '192.168.86.202'
PORT = 10000                 # CHANGED: Port 10000 (NC Port) supports %CRED commands
TIMEOUT = 3.0
POLL_RATE = 0.5

# ==========================================
# BROTHER PROTOCOL TYPE 2 HELPERS
# ==========================================

def calculate_checksum(payload_str):
    """
    Calculates the 2-digit Hex sum of the payload bytes.
    The payload includes the start/end newlines of the data section.
    """
    total_sum = sum(payload_str.encode('ascii'))
    return f"{total_sum & 0xFF:02X}"

def build_read_command(signal_type, start_addr, count):
    """
    Constructs the %CREDPLCR command.
    """
    # 1. Define End of Line
    # Machine parameter "Close block" is set to "LF", so we use \n
    EOL = "\n"

    # 2. Header (19 Bytes Fixed)
    # % (1) + C (1) + RED (3) + PLCR (4) + Signal(8) + Addr(4) + 00 (2)
    # Signal must be padded with spaces to 8 chars: "BDX     "
    sig_padded = f"{signal_type:<8}"
    addr_padded = f"{start_addr:04d}"
    header = f"%CREDPLCR{sig_padded}{addr_padded}00"
    
    # 3. Payload (Data Size)
    # Format: [EOL] + Size + [EOL]
    size_str = f"{count:04d}"
    payload_inner = f"{EOL}{size_str}{EOL}"
    
    # 4. Checksum
    # Calculated on the inner payload including EOLs
    checksum = calculate_checksum(payload_inner)
    
    # 5. Full Packet
    # Header + Payload + Checksum + % + Final EOL
    full_command = f"{header}{payload_inner}{checksum}%{EOL}"
    
    return full_command

def parse_32bit_signed(low_word, high_word):
    """
    Combines two 16-bit words into a 32-bit signed integer.
    Brother C00 uses Little-Endian word order for 32-bit values.
    """
    combined = (high_word << 16) | low_word
    if combined >= 0x80000000:
        combined -= 0x100000000
    return combined

# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    print(f"Connecting to Brother C00 at {MACHINE_IP}:{PORT}...")
    
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(TIMEOUT)
        sock.connect((MACHINE_IP, PORT))
        print("Connected.")
        
        # Reading BDX000 to BDX031 (32 registers)
        # BDX000-005 are typically Machine Coordinates (X, Y, Z)
        SIGNAL = "BDX"
        START_ADDR = 0
        COUNT = 32

        while True:
            try:
                # 1. Send Command
                cmd = build_read_command(SIGNAL, START_ADDR, COUNT)
                sock.sendall(cmd.encode('ascii'))
                
                # 2. Receive Response
                response = sock.recv(4096)
                
                if not response:
                    print("No data received.")
                    break

                # 3. Parse Response
                decoded = response.decode('ascii', errors='ignore')
                lines = decoded.split('\n')
                
                # Filter empty lines
                clean_lines = [x.strip() for x in lines if x.strip()]
                
                if len(clean_lines) < 3:
                    continue
                    
                header = clean_lines
                
                # Check for Completion Code (last 2 chars of header)
                # Success = "00"
                if header[-2:] != "00":
                    print(f"Error Response from NC: {header}")
                    continue

                # Extract Data (Skip Header and Size, ignore Checksum/Footer)
                data_tokens = clean_lines[2:-1] 
                
                data_values = []
                for token in data_tokens:
                    if '%' not in token: 
                        try:
                            data_values.append(int(token))
                        except ValueError:
                            pass

                # 4. Display Output
                os.system('cls' if os.name == 'nt' else 'clear')
                print(f"--- PLC Data via NC Port ({PORT}) ---")
                
                if len(data_values) >= 6:
                    x_val = parse_32bit_signed(data_values, data_values[2])
                    y_val = parse_32bit_signed(data_values[3], data_values[4])
                    z_val = parse_32bit_signed(data_values[5], data_values[6])
                    
                    print(f"X Machine: {x_val / 1000.0:.3f}")
                    print(f"Y Machine: {y_val / 1000.0:.3f}")
                    print(f"Z Machine: {z_val / 1000.0:.3f}")
                
                print("-" * 30)
                print("Raw Registers (BDX000-009):")
                for i, val in enumerate(data_values[:10]):
                    print(f"BDX{i:03d}: {val}")

            except socket.timeout:
                print("Timeout - Machine did not respond. (Verify IP/Port)")
            
            time.sleep(POLL_RATE)

    except KeyboardInterrupt:
        print("\nStopped.")
    except Exception as e:
        print(f"\nConnection Error: {e}")
    finally:
        if sock:
            sock.close()

if __name__ == "__main__":
    main()