import socket
import time
import os

# --- CONFIGURATION ---
MACHINE_IP = '192.168.86.202'
PORT = 10000
POLL_INTERVAL = 1.0

# --- MONITOR TARGETS ---
MONITOR_LIST = [
    {'name': 'Program No.',    'type': 'PROG',  'addr': ''},
    {'name': 'Macro #500',     'type': 'MACRO', 'addr': 500}, 
    {'name': 'X Pos (#5021)',  'type': 'MACRO', 'addr': 5021},
    {'name': 'Door (X28)',     'type': 'PLC',   'addr': 'X028'},
]

class BrotherNC:
    def __init__(self, ip, port):
        self.ip = ip
        self.port = port

    def calculate_checksum(self, payload_str):
        # Sum of ASCII values % 16
        total_sum = sum(payload_str.encode('ascii'))
        remainder = total_sum % 16
        return f"{remainder:02d}"

    def send_command(self, item):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Increased timeout to catch slow responses vs no response
        sock.settimeout(3.0) 
        
        try:
            sock.connect((self.ip, self.port))
            
            # --- CONSTRUCT PACKET ---
            cmd, func, msg = "RED", "", ""

            if item['type'] == 'PROG':
                func = "PRGN"
                msg = "        " # 8 spaces
            elif item['type'] == 'MACRO':
                func = "MCNM"
                msg = f"{str(item['addr']):<8}"
            elif item['type'] == 'PLC':
                func = "PLCD"
                p_type = item['addr']     # e.g., 'X'
                p_num  = item['addr'][1:]    # e.g., '028'
                msg = f"{p_type:<4}{p_num:>4}" 

            # 1. Header body
            header_body = f"C{cmd}{func}{msg}00"
            
            # 2. Payload with Start % and Newline (LF)
            # IMPORTANT: Matches 'End of block: 1: LF' parameter
            payload = f"%{header_body}\n"
            
            # 3. Checksum
            checksum = self.calculate_checksum(payload)
            
            # 4. Final Packet (Payload + Checksum + Footer %)
            final_packet = f"{payload}{checksum}%"
            
            # Send
            sock.sendall(final_packet.encode('ascii'))
            
            # Receive
            response = sock.recv(4096).decode('ascii', errors='ignore')
            return self.parse_response(response)

        except socket.timeout:
            return "Err: Timed Out (Check 'End of block' param)"
        except ConnectionRefusedError:
            return "Err: Conn Refused (Check IP/Port)"
        except Exception as e:
            return f"Err: {str(e)[:20]}"
        finally:
            sock.close()

    def parse_response(self, response):
        try:
            if len(response) < 5: return "Empty Resp"
            lines = response.split('\n')
            
            # Header check: %R...
            header = lines.strip()
            if len(header) < 2: return "Bad Header"
            
            # Completion Code is last 2 chars of header
            # Example: %RREDMCNM.......00
            err_code = header[-2:]
            
            if err_code != "00":
                # Common Codes: 07=Not Found, 05=Busy, 01=Format Err
                return f"NC Error {err_code}"
                
            # Data is usually on the second line
            if len(lines) > 1:
                return lines[1].strip()
            return "OK (No Value)"
            
        except:
            return "Parse Err"

def main():
    nc = BrotherNC(MACHINE_IP, PORT)
    print(f"Connecting to {MACHINE_IP}...")
    
    try:
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print(f"Brother C00 Monitor | IP: {MACHINE_IP}")
            print("Note: Ensure 'Header/footer' = 1, 'End of block' = 1")
            print("-" * 50)
            print(f"{'Name':<15} | {'Type':<8} | {'Value'}")
            print("-" * 50)

            for item in MONITOR_LIST:
                val = nc.send_command(item)
                print(f"{item['name']:<15} | {item['type']:<8} | {val}")

            print("-" * 50)
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\nStopping...")

if __name__ == "__main__":
    main()