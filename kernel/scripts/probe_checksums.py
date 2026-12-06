
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_checksums(text):
    s = sum(ord(c) for c in text)
    return {
        "mod16_hex": f"{s % 16:02X}",      # 00-0F
        "mod16_dec": f"{s % 16:02d}",      # 00-15
        "mod256_hex": f"{s % 256:02X}",    # 00-FF
        "mod100_dec": f"{s % 100:02d}",    # 00-99
        "zero": "00"
    }

async def probe():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Base Header (19 chars + %)
        # "Character immediately preceding the LF in the footer"
        # If Footer starts with LF, then it's the last char of Header.
        header = "%CREDPLCD00000001  %" 
        
        # Calculate possible checksums
        sums = get_checksums(header)
        
        # Variations to test
        # Format: (Description, EOL)
        variations = [
            ("Mod 16 Hex (User Manual)", sums['mod16_hex'], ""),
            ("Mod 16 Hex + CRLF",        sums['mod16_hex'], "\r\n"),
            ("Mod 256 Hex (Standard)",   sums['mod256_hex'], ""),
            ("Mod 256 Hex + CRLF",       sums['mod256_hex'], "\r\n"),
            ("Mod 16 Decimal",           sums['mod16_dec'], ""),
            ("Zero Checksum",            "00", "")
        ]

        print(header)
        print(f"Calculated Checksums: {sums}")

        for name, ss, eol in variations:
            # Construct Payload
            # Header + LF + ss + % + EOL
            payload = f"{header}\n{ss}%{eol}"
            
            print(f"\n--- Sending: {name} ---")
            print(f"Payload: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                # Short timeout to cycle quickly
                data = await asyncio.wait_for(reader.read(1024), timeout=1.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE: {decoded}")
                # If we get a response, STOP! We found it.
                break 
            except asyncio.TimeoutError:
                print("Response: <TIMEOUT>")
            
            # Reconnect for next test to ensure clean state? 
            # Or just wait a bit. Machine might buffer garbage.
            # Ideally reset connection but that's slow.
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe())
