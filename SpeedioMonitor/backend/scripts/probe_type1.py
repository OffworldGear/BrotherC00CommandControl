
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def probe_type1():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Protocol Type 1: Input Request
        # Format: % L <Data Name (8 bytes)> ; %
        # No checksum mentioned in summary for Type 1 simple request?
        # Or maybe standard footer? 
        # Notebook LM: "Input Request: % L <Data Name (8 chars)> ; %"
        
        data_names = [
            "WKCNTR  ", # Work Counter (Common)
            "MAINTC  ", # Maintenance
            "POS     ", # Position?
            "POSS01  ", # Coordinate Zero?
            "TOLC01  ", # Tool List?
            "PRD3    ", # Status Log
        ]

        for name in data_names:
            # Ensure 8 chars
            dname = f"{name:<8}"[:8]
            packet = f"%L{dname};%"
            
            print(f"\n--- Sending (Type 1: {dname}) ---")
            print(f"TX: {repr(packet)}")
            
            writer.write(packet.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=1.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE: {decoded}")
                # Found it?
                break
            except asyncio.TimeoutError:
                print("Response: <TIMEOUT>")
                
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_type1())
