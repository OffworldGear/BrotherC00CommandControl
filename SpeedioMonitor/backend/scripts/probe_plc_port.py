
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 20000

async def probe_plc():
    print(f"Connecting to PLC PORT {PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print("✅ Connected!")
        
        # Golden Packet for BDX 0000 (X Axis)
        # Header: %CREDPLCDBDX 0000  
        # Checksum: 09 (Mod 16 Decimal)
        # Footer: \n09%
        payload = "%CREDPLCDBDX 0000  \n09%"
        
        print(f"TX: {repr(payload)}")
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
            print(f"🎉 RX: {data.decode('ascii', errors='ignore')}")
            print(f"   Hex: {data.hex()}")
        except asyncio.TimeoutError:
            print("RX: <TIMEOUT>")
            
        print("Closing...")
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_plc())
