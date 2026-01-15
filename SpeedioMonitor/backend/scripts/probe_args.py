
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_checksum_mod16_hex(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02X}"

async def probe_args():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # We assume 19-byte header + final %, + LF ss % footer.
        # Fixed parts: %CREDPLCD
        # Variable: s1-s8 (8 bytes)
        # Variable: r1-r2 (2 bytes) -> '  '
        
        # Helper to build packet
        def build_packet(arg_str, padding_char=' '):
            # Ensure arg is 8 chars
            arg = f"{arg_str:{padding_char}<8}"[:8]
            # Header inner (17 chars after start %)
            # C (1) + RED (3) + PLCD (4) + arg (8) + '  ' (2)
            header_inner = f"CREDPLCD{arg}  "
            
            # Full header str for checksum
            # % + Header + %
            header_full = f"%{header_inner}%"
            
            # Checksum
            ss = get_checksum_mod16_hex(header_full)
            
            # Packet: Header + LF + ss + %
            return f"{header_full}\n{ss}%", f"Arg: '{arg}'"

        tests = [
            "00000001",   # Address 0, count 1 (Standard?)
            "00000000",   # Address 0?
            "01000001",   # Bank 1?
            "BDX000",     # Explicit Name
            "BDX0",       # Short Name
            "X0000",      # X register?
            "R0000",      # R register
            ",0000001",   # Comma prefix?
            "0000,001",   # Comma separation
        ]

        for t in tests:
            packet, desc = build_packet(t)
            print(f"\n--- Sending ({desc}) ---")
            print(f"TX: {repr(packet)}")
            
            writer.write(packet.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=1.5)
                print(f"🎉 RESPONSE: {data.decode('ascii', errors='ignore')}")
                break
            except asyncio.TimeoutError:
                print("Response: <TIMEOUT>")
                
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_args())
