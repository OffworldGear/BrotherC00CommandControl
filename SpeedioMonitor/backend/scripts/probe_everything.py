
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORTS = [10000, 20000]

async def probe_everything():
    print(f"Target: {HOST}")
    
    # Golden PLCD Packet
    # Header: %CREDPLCDBDX 0000  
    # Footer: \n09%
    payload_golden = "%CREDPLCDBDX 0000  \n09%"
    
    # Alternative: Read Status (Type 1?)
    payload_stat = "%01"
    
    for port in PORTS:
        print(f"\n==========================================")
        print(f"Testing PORT {port}...")
        try:
            reader, writer = await asyncio.open_connection(HOST, port)
            print(f"✅ Connected to Port {port}")
            
            # stability delay
            await asyncio.sleep(0.5)
            
            # Test 1: Golden Packet
            print(f"Sending Golden Payload: {repr(payload_golden)}")
            writer.write(payload_golden.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
                print(f"🎉 RESPONSE on Port {port}: {data.decode('ascii', errors='ignore')}")
                print(f"Hex: {data.hex()}")
            except asyncio.TimeoutError:
                print(f"Result: <TIMEOUT>")
            
            # Test 2: If timeout, maybe try simple keep alive or status?
            # Only if socket is still open.
            if not writer.is_closing():
                print(f"Sending Status Check: {repr(payload_stat)}")
                writer.write((payload_stat + "\r\n").encode('ascii'))
                await writer.drain()
                try:
                    data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
                    print(f"🎉 STATUS RESPONSE on Port {port}: {data}")
                except:
                    pass

            print("Closing...")
            writer.close()
            await writer.wait_closed()
            
        except Exception as e:
            print(f"❌ Connection Error on Port {port}: {e}")

if __name__ == "__main__":
    asyncio.run(probe_everything())
