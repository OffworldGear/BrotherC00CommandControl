
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
# Common ports + Brother specific ranges
PORTS_TO_SCAN = [
    21, 23, 80, 502, # FTP, Telnet, Web, Modbus
    8193, # High-Speed Ethernet (standard on newer models)
    10000, 10001, 10002, 
    20000, 20001, 
    4190, 4191, # Legacy Brother
]

# Or scan a small range if needed
# PORTS_TO_SCAN = range(9990, 10010)

print(f"Scanning IP: {HOST} for open ports...")

open_ports = []

for port in PORTS_TO_SCAN:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5) # Fast timeout
        result = s.connect_ex((HOST, port))
        if result == 0:
            print(f"✅ Port {port} is OPEN!")
            open_ports.append(port)
        else:
             pass # Closed or filtered
        s.close()
    except Exception as e:
        print(f"Error scanning port {port}: {e}")

print("\n--- Scan Results ---")
if open_ports:
    print(f"Found Open Ports: {open_ports}")
    print("Likely Candidates:")
    if 21 in open_ports: print("- Port 21 (FTP): Used for file transfer (Program upload/download)")
    if 10000 in open_ports: print("- Port 10000: Standard NC Data Output")
    if 8193 in open_ports: print("- Port 8193: High Speed Ethernet (HSSB)")
else:
    print("❌ No open ports found in the scan list.")
    print("Please check: 1. Cabling 2. Firewall 3. 'Remote Operation' Setting on Machine")
