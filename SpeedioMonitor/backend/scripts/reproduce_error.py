
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_mod16_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}" # Decimal 2-digit per User Manual? Or Hex?
    # User said "Result: Checksum ss is 09" for remainder 9.
    # If remainder is 10, is it "10" or "0A"?
    # "2-digit decimal checksum". Implies "10".
    # Let's try both if >= 10.

def get_mod16_hex(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02X}"

async def bisect():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # The packet that caused CM7509 (Format Error) previously:
        # Header: %CREDPLCD00000001  % (20 bytes)
        # Footer: LF + 4C + %
        
        header = "%CREDPLCD00000001  %"
        
        # Calculate Checksums
        chk_dec = get_mod16_checksum(header) # e.g. "08"
        chk_hex = get_mod16_hex(header)      # e.g. "08"
        
        # Variations
        packets = [
            ("Original Error Packet (Mod256 Hex)", f"{header}\n4C%"),
            ("Fixed Checksum (Mod16 Decimal)",     f"{header}\n{chk_dec}%"),
            ("Fixed Checksum (Mod16 Hex)",         f"{header}\n{chk_hex}%"),
            ("Fixed + CRLF",                       f"{header}\n{chk_dec}%\r\n"),
            
            # Try the "Golden" header again but with CRLF at end?
            # Header: %CREDPLCDBDX 0000  % (20 bytes)
            # Checksum: 09
            ("Golden Packet + CRLF",               "%CREDPLCDBDX 0000  %\n09%\r\n")
        ]

        print(f"Base Header checksums -> Dec: {chk_dec}, Hex: {chk_hex}")

        for name, payload in packets:
            print(f"\n--- Sending: {name} ---")
            print(f"TX: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=2.0)
                print(f"🎉 RESPONSE: {data.decode('ascii', errors='ignore')}")
            except asyncio.TimeoutError:
                print("Response: <TIMEOUT>")
                
            await asyncio.sleep(0.5)
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(bisect())
