
import socket
import time
import sys

# Force UTF-8 for Windows Console
sys.stdout.reconfigure(encoding='utf-8')

def calculate_checksum(command_header):
    """
    Calculates the 2-digit decimal checksum as per Protocol Type 2.
    Sums ASCII values from '%' to the end of arguments, divides by 16, 
    and returns the remainder.
    """
    ascii_sum = sum(ord(c) for c in command_header)
    return f"{ascii_sum % 16:02d}"

def construct_type2_command(register_type, register_num):
    """
    Constructs a 19-byte header and 4-byte footer.
    Example: CREDPLCDBDX 0000   [2, 4].
    """
    # Byte 1-17: Start (%) + identifier (C) + Type (RED) + Func (PLCD) + Args (padded)
    # Pads register type to 4 chars and number to 4 chars
    args = f"{register_type:<4}{register_num:04d}"
    
    # 19 bytes header: % (1) + C (1) + RED (3) + PLCD (4) + args (8) + Spaces (2)
    header = f"%CREDPLCD{args}  " 
    
    checksum = calculate_checksum(header)
    footer = f"\n{checksum}%" # 4 bytes: LF + ss + %
    
    return (header + footer).encode('ascii')

def decode_32bit(low_val, high_val):
    """
    Reconstructs 32-bit data from two 16-bit registers.
    Logic: (High << 16) | (Low & 0xFFFF).
    """
    # Python handles large integers automatically, but to simulate 32-bit signed:
    val = (high_val << 16) | (low_val & 0xFFFF)
    # If standard signed 32-bit conversion needed:
    if val & 0x80000000:
        val -= 0x100000000
    return val

def get_machine_data(ip):
    port = 10000
    # Register map for Machine Coordinates (BDX) and Spindle Speed [5-7]
    registers = {
        "X": (0, 1), "Y": (2, 3), "Z": (4, 5), "Spindle": (98, 99)
    }
    
    print(f"Connecting to {ip}:{port}...")
    
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(2.0)
            s.connect((ip, port))
            print("✅ Connected!")
            
            for label, (low_reg, high_reg) in registers.items():
                # Poll Low Word
                cmd_low = construct_type2_command("BDX ", low_reg)
                print(f"TX ({label}_L): {cmd_low}")
                s.sendall(cmd_low)
                
                resp_low = s.recv(1024).decode('ascii').strip()
                print(f"RX ({label}_L): {resp_low}")
                
                # Parse logic: extract numeric string between header/footer [4]
                # Response: %RREDPLCDBDX 000000... <DATA> ... \nxx%
                # NotebookLM says: "numeric string between header/footer"
                # Actually, the example response was: %RREDPLCDBDX 000000% ??
                # Let's hope the response format becomes clear from the log.
                # Assuming NotebookLM snippet `int(low_resp[19:-4].strip())` is correct.
                # 19 bytes header, 4 bytes footer.
                # Data is in between.
                
                try: 
                    # Only parse if response is long enough
                    if len(resp_low) > 23:
                         low_val = int(resp_low[19:-4].strip())
                    else:
                         low_val = 0
                         print("  -> Warn: Response too short")
                except: 
                    low_val = 0
                    print("  -> Warn: Parse fail")

                # Poll High Word
                cmd_high = construct_type2_command("BDX ", high_reg)
                s.sendall(cmd_high)
                resp_high = s.recv(1024).decode('ascii').strip()
                # print(f"RX ({label}_H): {resp_high}")
                
                try:
                    if len(resp_high) > 23:
                        high_val = int(resp_high[19:-4].strip())
                    else:
                        high_val = 0
                except:
                    high_val = 0
                
                val_32 = decode_32bit(low_val, high_val)
                print(f"  -> {label}: {val_32}")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_machine_data("192.168.86.202")
