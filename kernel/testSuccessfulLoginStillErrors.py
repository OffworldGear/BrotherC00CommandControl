import socket
import time

class BrotherC00_FinalKey:
    def __init__(self, machine_ip, local_ip, port=10000):
        self.machine_ip = machine_ip
        self.local_ip = local_ip
        self.port = port
        self.timeout = 5.0 # Increased timeout for Login

    def send_packet(self, s, label, payload):
        print(f"\n--- Sending {label} ---")
        # 1. ADD CRLF (Required by your machine setting)
        full_packet = payload + "\r\n"
        print(f"[Tx] {repr(full_packet)}")
        
        s.sendall(full_packet.encode('ascii'))
        
        try:
            response = s.recv(1024)
            if response:
                print(f"[Rx Raw] {response}")
                print(f"[Rx Str] {response.decode('ascii', errors='ignore').strip()}")
                return True
            else:
                print("[Fail] Socket closed remotely.")
        except socket.timeout:
            print(f"[Fail] Timeout. Machine ignored {label}.")
        return False

    def run(self):
        print(f"Connecting to {self.machine_ip} from {self.local_ip}...")
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(self.timeout)
            
            # 2. NETWORK BIND (Required by 'Host IP' in CMPR1.NC)
            s.bind((self.local_ip, 0)) 
            s.connect((self.machine_ip, self.port))
            print("[Success] Connected.")

            # 3. LOGIN COMMAND (Required by 'D001,1' Security)
            # Format: % C CLN (Space padded) 00
            # Note: We try the 19-byte standard first.
            login_cmd = "%CCLN             00"
            
            if self.send_packet(s, "LOGIN HANDSHAKE", login_cmd):
                print(">>> LOGIN ACCEPTED! Access Granted. <<<")
                
                # 4. DATA READ (Now it should work)
                # Read X-Axis (BDX000)
                read_cmd = "%CRED PLCDBDX000  00"
                self.send_packet(s, "READ COMMAND", read_cmd)
            else:
                print(">>> Login Failed. Retrying with '17-Byte' Login format...")
                # Retry with Short Format (No '00')
                self.send_packet(s, "SHORT LOGIN", "%CCLN             ")

            s.close()
            
        except OSError as e:
            print(f"[Error] Network Bind Failed: {e}")
            print("Ensure 192.168.86.51 is your actual WiFi IP!")

if __name__ == "__main__":
    # Your Config from CMPR1.NC
    MACHINE = "192.168.86.202"
    MY_PC   = "192.168.86.51"
    
    app = BrotherC00_FinalKey(MACHINE, MY_PC)
    app.run()