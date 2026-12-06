
import asyncio
import socket
import sys

# Raw Byte Test
# Goal: Send the EXACT bytes for "%CREDPLCDBDX 0000  \n09%"
# To ensure no hidden \r or encoding weirdness.

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def raw_byte_test():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Construct exact byte array
        # Header: %CREDPLCDBDX 0000  
        # Hex: 25 43 52 45 44 50 4C 43 44 42 44 58 20 30 30 30 30 20 20
        header_bytes = b'\x25\x43\x52\x45\x44\x50\x4C\x43\x44\x42\x44\x58\x20\x30\x30\x30\x30\x20\x20'
        
        # Checksum calculation on these bytes
        s = sum(header_bytes)
        chk = s % 16
        print(f"Sum: {s}, Remainder: {chk}") 
        # Manual verify: 1017 % 16 = 9. Correct.
        
        # Footer: \n09%
        # LF (0A) + 0 (30) + 9 (39) + % (25)
        # Checksum is "09" -> ASCII chars '0' and '9'.
        footer_bytes = b'\x0A\x30\x39\x25'
        
        payload = header_bytes + footer_bytes
        
        print(f"Sending Bytes: {payload.hex().upper()}")
        print(f"ASCII: {payload}")
        
        writer.write(payload)
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
            print(f"🎉 RX: {data}")
            print(f"RX Hex: {data.hex()}")
        except asyncio.TimeoutError:
             print("RX: <TIMEOUT>")

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(raw_byte_test())
