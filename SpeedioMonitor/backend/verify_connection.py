
from speedio_interface import SpeedioInterface
import time

def main():
    print("--- Brother Speedio Verification Tool ---")
    ip_address = input("Enter Machine IP Address [default: 192.168.86.202]: ").strip()
    if not ip_address:
        ip_address = '192.168.86.202'
    
    port_input = input("Enter Port [default: 10000]: ").strip()
    port = int(port_input) if port_input else 10000

    print(f"\nTargeting: {ip_address}:{port}")
    
    interface = SpeedioInterface(ip_address, port)
    
    print("Connecting...")
    if interface.connect():
        print("✅ TCP Connection Established")
        
        print("\nSending 'CRED DATE' (Get Date/Time) command...")
        # Command: Read Date/Time
        # Header should be: %CREDDATE        
        # We use the helper method which handles this
        response = interface.get_date()
        
        if response:
            print(f"✅ Response Received!")
            print(f"Raw Response: {repr(response)}")
            
            # Basic parsing check
            if len(response) >= 19:
                header = response[:19]
                completion_code = header[17:19]
                print(f"Header: {header}")
                print(f"Completion Code: {completion_code} ({'Normal' if completion_code == '00' else 'Error'})")
                
                if len(response) > 23:
                    # Header(19) + LF(1) + Date(14) + LF(1) + CS(2) + %(1) = 38 bytes ideally
                    parts = response.split('\n')
                    if len(parts) >= 2:
                        print(f"Data Payload: {parts[1]}")
        else:
            print("❌ No response or empty response received.")
            
        interface.disconnect()
    else:
        print("❌ Failed to connect to machine.")

if __name__ == "__main__":
    main()
