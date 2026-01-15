
from speedio_interface import SpeedioInterface
import argparse
import sys

# Force UTF-8 for console output
sys.stdout.reconfigure(encoding='utf-8')

def main():
    parser = argparse.ArgumentParser(description="Brother Speedio Verification Tool")
    parser.add_argument("--ip", default="192.168.86.202", help="Machine IP Address")
    parser.add_argument("--port", type=int, default=10000, help="Machine Port")
    args = parser.parse_args()

    print("--- Brother Speedio Verification Tool ---")
    print(f"Targeting: {args.ip}:{args.port}")
    
    interface = SpeedioInterface(args.ip, args.port)
    
    print("Connecting...")
    if interface.connect():
        print("✅ TCP Connection Established")
        
        print("\nSending 'CRED DATE' (Get Date/Time) command...")
        response = interface.get_date()
        
        if response:
            print(f"✅ Response Received!")
            print(f"Raw Response: {repr(response)}")
            
            if len(response) >= 19:
                header = response[:19]
                completion_code = header[17:19]
                print(f"Header: {header}")
                print(f"Completion Code: {completion_code} ({'Normal' if completion_code == '00' else 'Error'})")
                
                if len(response) > 23:
                    parts = response.split('\n')
                    if len(parts) >= 2:
                        print(f"Data Payload: {parts[1]}")
        else:
            print("❌ No response or empty response received.")
            
        interface.disconnect()
    else:
        print("❌ Failed to connect to machine.")
        sys.exit(1)

if __name__ == "__main__":
    main()
