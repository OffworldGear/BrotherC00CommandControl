
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_checksum_mod16(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def probe_structure():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Hypothesis: 
        # Manual says "19-Byte Header", but lists Bytes to 19 (r2), THEN "Final Header Byte (%)".
        # This implies Total Length = 20 Bytes.
        # Structure: % (1) + ... + % (1)
        
        # Header Content (Between % and %)
        # C (1) + RED (3) + PLCD (4) + "BDX 0000" (8) + "  " (2) = 18 Bytes.
        # Plus Start % = 19 Bytes.
        # Plus End % = 20 Bytes.
        
        # So "19-Byte Header" might mean "19 bytes starting from %".
        # And then the 20th byte is the closing %.
        
        inner = "CREDPLCDBDX 0000  " # 18 chars
        header = f"%{inner}%"      # 20 chars
        
        print(f"Header: '{header}' (Len: {len(header)})")
        
        # Checksum Range: "Leading % ... through last char of Data".
        # For Read, no data. So Checksum = Sum(Header).
        chk = get_checksum_mod16(header)
        print(f"Checksum: {chk}")
        
        # Footer: LF + ss + %
        # Terminator: LF (User set EOB=1)
        payload = f"{header}\n{chk}%\n"
        
        print(f"TX: {repr(payload)}")
        
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
            print(f"🎉 RESPONSE: {data.decode('ascii', errors='ignore')}")
        except asyncio.TimeoutError:
             print("Result: <TIMEOUT>")

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_structure())
