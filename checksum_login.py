import socket

class BrotherC00_Mod16_Login:
    def __init__(self, machine_ip, local_ip):
        self.machine_ip = machine_ip
        self.local_ip = local_ip
        self.port = 10000
        self.timeout = 3.0

    def compute_checksum_mod16(self, data_str):
        # LOGIC FROM 'scan_registers.py':
        # Sum of bytes % 16, formatted as 2-digit decimal
        total_sum = sum(data_str.encode('ascii'))
        checksum_val = total_sum % 16
        return f"{checksum_val:02d}"

    def send_packet(self, label, cmd, func, msg, reserve_val):
        print(f"\n--- {label} ---")
        
        # 1. BUILD HEADER BODY
        # Format: C + CMD(3) + FUNC(4) + MSG(8) + RES(2)
        # Note: We do NOT include the % here yet.
        header_body = f"C{cmd:<3}{func:<4}{msg:<8}{reserve_val}"
        
        # 2. CALCULATE CHECKSUM
        # Logic from script: Checksum is calculated on (HeaderBody + \r)
        payload_for_math = header_body + "\r"
        chk = self.compute_checksum_mod16(payload_for_math)
        
        # 3. ASSEMBLE FULL PACKET
        # Structure from script: % + HeaderBody + \r\n + Checksum + %
        full_packet = f"%{header_body}\r\n{chk}%"
        
        print(f"[Tx] {repr(full_packet)}")
        
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(self.timeout)
            s.bind((self.local_ip, 0)) # Network Fix
            s.connect((self.machine_ip, self.port))
            
            s.sendall(full_packet.encode('ascii'))
            
            response = s.recv(1024)
            s.close()
            
            if response:
                print(f"[Rx Raw] {response}")
                print(f"[Rx Str] {response.decode('ascii', errors='ignore').strip()}")
                if "00" in response.decode('ascii', errors='ignore'):
                    return True
            else:
                print("[Fail] Socket closed remotely.")
                
        except socket.timeout:
            print("[Fail] Timeout. Machine ignored the packet (Checksum mismatch?).")
        except Exception as e:
            print(f"[Error] {e}")
        return False

    def run(self):
        print(f"Connecting to {self.machine_ip} (Logic: Modulo 16 Checksum)...")
        
        # ATTEMPT 1: LOGIN with '00' Reserve (Standard for Login)
        if self.send_packet("LOGIN (ETH LGIN) - Res:00", "ETH", "LGIN", "", "00"):
            print(">>> LOGIN SUCCESS! <<<")
            # If successful, try reading
            self.send_packet("READ X-AXIS", "RED", "PLCD", "BDX000", "  ")
            return

        # ATTEMPT 2: LOGIN with Spaces Reserve (Like scan_registers.py)
        if self.send_packet("LOGIN (ETH LGIN) - Res:Spaces", "ETH", "LGIN", "", "  "):
            print(">>> LOGIN SUCCESS! <<<")
            self.send_packet("READ X-AXIS", "RED", "PLCD", "BDX000", "  ")

if __name__ == "__main__":
    MACHINE = "192.168.86.202"
    PC = "192.168.86.51"
    
    app = BrotherC00_Mod16_Login(MACHINE, PC)
    app.run()