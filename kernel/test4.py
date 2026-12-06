import socket

class BrotherC00_DirectRead:
    def __init__(self, machine_ip, local_ip):
        self.machine_ip = machine_ip
        self.local_ip = local_ip
        self.port = 10000
        self.timeout = 3.0

    def compute_checksum_mod16(self, data_str):
        # Proven Checksum Logic
        total_sum = sum(data_str.encode('ascii'))
        checksum_val = total_sum % 16
        return f"{checksum_val:02d}"

    def send_packet(self, label, cmd, func, msg, reserve_val):
        print(f"\n--- {label} ---")
        
        # 1. HEADER
        # C + CMD + FUNC + MSG + RES
        header_body = f"C{cmd:<3}{func:<4}{msg:<8}{reserve_val}"
        
        # 2. CHECKSUM
        # Calculated on Body + CR
        payload_for_math = header_body + "\r"
        chk = self.compute_checksum_mod16(payload_for_math)
        
        # 3. FULL FRAME
        # % + Body + CRLF + Checksum + %
        full_packet = f"%{header_body}\r\n{chk}%"
        
        print(f"[Tx] {repr(full_packet)}")
        
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(self.timeout)
            s.bind((self.local_ip, 0))
            s.connect((self.machine_ip, self.port))
            
            s.sendall(full_packet.encode('ascii'))
            
            response = s.recv(1024)
            s.close()
            
            if response:
                print(f"[Rx Raw] {response}")
                print(f"[Rx Str] {response.decode('ascii', errors='ignore').strip()}")
                
                # If we get "00", we have data!
                if "00" in response.decode('ascii', errors='ignore'):
                    print(">>> SUCCESS! Data Received. <<<")
                    return True
                elif "02" in response.decode('ascii', errors='ignore'):
                    print(">>> Error 02: Machine rejected Read command.")
            else:
                print("[Fail] Socket closed remotely.")
                
        except socket.timeout:
            print("[Fail] Timeout.")
        except Exception as e:
            print(f"[Error] {e}")
        return False

    def run(self):
        print(f"Connecting to {self.machine_ip}...")
        
        # DIRECT READ ATTEMPT
        # We use Reserve="  " (Two Spaces) to match scan_registers.py
        # Command: RED PLCD BDX000
        self.send_packet("READ X-AXIS (Direct)", "RED", "PLCD", "BDX000", "  ")

if __name__ == "__main__":
    MACHINE = "192.168.86.202"
    PC = "192.168.86.51"
    
    app = BrotherC00_DirectRead(MACHINE, PC)
    app.run()