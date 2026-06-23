
import asyncio
import sys

# LEGACY PROBE (Header OFF)
# Tests if the machine has reverted to "Simple" mode (No % Header, No Checksum)

HOST = '192.168.86.202'
PORTS = [10000, 20000]

async def probe_legacy(port):
    print(f"\nProbing LEGACY MODE on Port {port}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, port)
        print(" Connected.")
        
        # Test 1: Simple READ (No %)
        # "CREDPLCDBDX 0000" + CRLF
        cmd = "CREDPLCDBDX 0000"
        payload = f"{cmd}\r\n"
        
        print(f"   Sending: {repr(payload)}")
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
            decoded = data.decode('ascii', errors='ignore').strip()
            print(f" RESPONSE: {decoded}")
            return True
        except asyncio.TimeoutError:
            print("   -> Timeout (Strict Type 1 failed)")

        # Test 2: Standard Status Query (%01) - Some brother machines use this universally
        payload2 = "%01\r\n"
        print(f"   Sending: {repr(payload2)}")
        writer.write(payload2.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
            decoded = data.decode('ascii', errors='ignore').strip()
            print(f" RESPONSE: {decoded}")
            return True
        except asyncio.TimeoutError:
            print("   -> Timeout (%01 failed)")

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"   Error: {e}")
    
    return False

async def main():
    for p in PORTS:
        if await probe_legacy(p):
            print("\nLEGACY MODE CONFIRMED!")
            break
            
if __name__ == "__main__":
    asyncio.run(main())
