
import socket
import time
import sys

# Force UTF-8 for console output to avoid 'charmap' errors on Windows
sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORTS = {'NC': 10000, 'PLC': 20000}

def test_connection(name, port):
    print(f"[{name}] Attempting connection to {HOST}:{port}...")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect((HOST, port))
        
        # Connection successful!
        print(f"[{name}] ✅ SUCCESS! Connected to Port {port}")
        
        try:
            initial_data = s.recv(1024)
            if initial_data:
                print(f"[{name}] Received Banner: {initial_data.decode('utf-8', 'ignore').strip()}")
        except socket.timeout:
            print(f"[{name}] No immediate banner received")
            
        s.close()
        return True
    except ConnectionRefusedError:
        print(f"[{name}] ❌ Connection REFUSED (Port {port} is closed)")
        # If Port 10000 is refused, machine might need "Active Discovery" or "Remote Operation" enabled.
        return False
    except socket.timeout:
        print(f"[{name}] ❌ Connection TIMEOUT (Host unreachable or firewall)")
        return False
    except Exception as e:
        print(f"[{name}] ❌ Error: {e}")
        return False

print("--- Starting Brother Speedio Connection Test ---")
test_connection('NC', PORTS['NC'])
print("-" * 30)
test_connection('PLC', PORTS['PLC'])
print("--- Test Complete ---")
