
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def calc_checksum_golden(text):
    # Formula: Sum of ASCII decimal values of all included characters
    # (from initial % to char before LF)
    # Divide by 16, remainder is 2-digit decimal checksum.
    
    total = sum(ord(c) for c in text)
    remainder = total % 16
    return f"{remainder:02d}"

async def probe_golden():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Golden String Construction
        # Header: %CREDPLCDBDX 0000  
        # Note specifically:
        # BDX (3 chars) + Space (1 char) -> "BDX "
        # 0000 (4 chars)
        # Space (1 char)
        # Space (1 char)
        
        header = "%CREDPLCDBDX 0000  "
        print(f"Header Length: {len(header)}") # Should be 19
        
        chk = calc_checksum_golden(header)
        print(f"Calculated Checksum: {chk}") # Should be 09
        
        # Footer: LF + ss + %
        payload = f"{header}\n{chk}%"
        
        print(f"\n--- Sending Golden Packet ---")
        print(f"TX: {repr(payload)}")
        
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
            ascii_resp = data.decode('ascii', errors='ignore').strip()
            print(f"🎉 RESPONSE: {ascii_resp}")
            print(f"Hex Dump: {data.hex()}")
        except asyncio.TimeoutError:
            print("Response: <TIMEOUT>")
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_golden())
