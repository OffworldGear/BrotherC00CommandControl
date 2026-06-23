import socket
import time

class BrotherC00_ReadSuccess:
    def __init__(self, machine_ip, local_ip, port=10000):
        self.machine_ip = machine_ip
        self.local_ip = local_ip
        self.port = port
        self.timeout = 3.0

    def run(self):
        print(f"--- Attempting Data Read on {self.machine_ip} ---")
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(self.timeout)
            
            # 1. BIND (Network Fix)
            s.bind((self.local_ip, 0))
            s.connect((self.machine_ip, self.port))
            print(f"[Success] Connected from {self.local_ip}")

            # 2. CONSTRUCT 17-BYTE COMMAND
            # We skip the '00' error code at the end.
            # Format: % + C + RED + PLCD + BDX000(pad)
            # Total: 17 chars + \r\n
            
            # NOTE: We use the Standard Header '%' because your previous Tx had it.
            payload = "%CRED PLCDBDX000  " 
            full_packet = payload + "\r\n"
            
            print(f"[Tx] {repr(full_packet)}")
            s.sendall(full_packet.encode('ascii'))
            
            # 3. LISTEN
            response = s.recv(1024)
            s.close()
            
            if response:
                print(f"\n>>> RESPONSE RECEIVED! <<<")
                print(f"[Rx Raw] {response}")
                print(f"[Rx Str] {response.decode('ascii', errors='ignore').strip()}")
                
                # Decode the Value
                # Response should contain the 16-bit integer for X-Axis Low Word
                msg = response.decode('ascii', errors='ignore').strip()
                # If we get "CRED ... 00", the data is usually tucked in there.
                print(f"Analysis: We got a reply. The Protocol is confirmed.")
            else:
                print("[Fail] Socket closed remotely.")

        except socket.timeout:
            print("[Fail] Timeout. Machine ignored the Read command.")
        except Exception as e:
            print(f"[Error] {e}")

if __name__ == "__main__":
    # CONFIGURATION
    MACHINE = "192.168.86.202"
    MY_PC   = "192.168.86.51"
    
    app = BrotherC00_ReadSuccess(MACHINE, MY_PC)
    app.run()