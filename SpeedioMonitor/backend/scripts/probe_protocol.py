
import asyncio
import socket

# Force UTF-8 for console output
import sys
sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def probe():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Testing variations based on "Abnormal End 0002" (Format Error)
        # Previous attempts likely lacked spaces or specific padding.
        
        # Attempt 1: Spaces (Brother Type 2 often uses fixed width fields)
        # % C RED PLCD ...
        # Header: 19 bytes? 
        # % (1)
        # i1 (1) -> C
        # c1-c3 (3) -> RED
        # f1-f4 (4) -> PLCD
        # s1-s8 (8) -> 00000001 (Example?)
        
        commands = [
            # Try spaces
            "% C RED PLCD 000000,0001", 
            # Try fixed width padding (Spaces)
            "% C RED PLCD", 
            # Try old school %01 (Type 1 might be enabled?)
            "%01",
            # Try "Host Operation" header if Remote Op is on
            "% C OPR ....",
            # Try the exact string from a known library (FactoryWiz style)
            "%C RED PLCD 010000,0006",
        ]

        for cmd in commands:
            print(f"\nSending: '{cmd}'")
            writer.write(f"{cmd}\r\n".encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=3.0)
                print(f"Response: {data.decode('ascii', errors='ignore').strip()}")
                if "Error" not in data.decode('ascii'):
                    print("Example Success! Marking syntax.")
            except asyncio.TimeoutError:
                print("Response: <TIMEOUT>")
                
        writer.close()
        await writer.await_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe())
