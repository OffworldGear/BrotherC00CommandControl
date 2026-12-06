
import socket
import time
import sys

# Force UTF-8 for Windows Console
sys.stdout.reconfigure(encoding='utf-8')

IP = "192.168.86.202"
PORT = 10000

def compute_checksum(data_bytes):
    total_sum = sum(data_bytes)
    checksum_val = total_sum % 16
    return f"{checksum_val:02d}"

def send_command(sock, cmd_type, function, message):
    cmd_type = f"{cmd_type:<3}"[:3]
    function = f"{function:<4}"[:4]
    message = f"{message:<8}"[:8]
    reserve = "  "
    header = f"%C{cmd_type}{function}{message}{reserve}"
    
    payload_checksum_str = header[1:] + "\r"
    checksum_str = compute_checksum(payload_checksum_str.encode('ascii'))
    
    full_packet = f"{header}\r\n{checksum_str}%"
    
    sock.sendall(full_packet.encode('ascii'))
    
    try:
        response = sock.recv(4096).decode('ascii')
        return response.strip()
    except TimeoutError:
        return None

def parse_response(response):
    if not response: return None
    lines = response.split('\n')
    for line in lines:
        clean = line.strip()
        if not clean.startswith('%') and (',' in clean or clean.replace('-','').isdigit()):
            return clean
    return None


def scan():
    print(f"Connecting to {IP}:{PORT}...")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2.0)
        sock.connect((IP, PORT))
        print("✅ Connected.")
        
        # Scan BDX 60-303 (Max)
        print("\n--- Scanning BDX Registers (60-303) ---")
        for i in range(60, 304):
            try:
                cmd_arg = f"BDX {i}" 
                resp = send_command(sock, "RED", "PLCD", cmd_arg)
                val_str = parse_response(resp)
                if val_str:
                    val = int(val_str)
                    if val != 0 and val != -158: 
                        print(f"[BDX {i}]: {val}")
            except Exception as e:
                print(f"Error BDX {i}: {e}")
            time.sleep(0.015)

        # Scan D 0-60 (Data Registers)
        print("\n--- Scanning D Registers (0-60) ---")
        for i in range(0, 60):
            try:
                cmd_arg = f"D {i}" 
                resp = send_command(sock, "RED", "PLCD", cmd_arg)
                val_str = parse_response(resp)
                if val_str:
                    val = int(val_str)
                    if val != 0:
                        print(f"[D {i}]: {val}")
            except Exception as e:
                print(f"Error D {i}: {e}")
            time.sleep(0.02)
            
        print("\nScan Complete.")
        sock.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    scan()
