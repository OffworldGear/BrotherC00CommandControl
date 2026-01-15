
import asyncio
import socket
import sys

# Force UTF-8
sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_checksum_mod16(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def probe_final():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # We need to find the combination that works with:
        # Header/Footer = 1 (On)
        # Checksum = 1 (Valid)
        # EOB = 1 (LF) OR 0 (CRLF) - User said they saved changes, assuming LF?
        # If user selected "0: CR, LF" then we need CRLF.
        # If user selected "1: LF" then we need LF.
        
        # Candidate 1: NotebookLM Golden String (19 byte header, LF terminator?)
        # Header: %CREDPLCDBDX 0000  
        header_19 = "%CREDPLCDBDX 0000  "
        chk_19 = get_checksum_mod16(header_19) # 09
        
        # Candidate 2: 20 Byte Header (Closing %)
        header_20 = "%CREDPLCDBDX 0000  %"
        chk_20 = get_checksum_mod16(header_20) # 06?
        
        packets = [
            # Description, Payload
            
            # 1. Notebook Exact (Header 19 + LF Footer + LF EOB)
            ("19B + LF + LF", f"{header_19}\n{chk_19}%\n"),
            
            # 2. Notebook + CRLF EOB (Standard ASCII)
            ("19B + LF + CRLF", f"{header_19}\n{chk_19}%\r\n"),
            
            # 3. 20 Byte Header (Closing %) + LF
            ("20B + LF + LF", f"{header_20}\n{chk_20}%\n"),
            
            # 4. 20 Byte Header + CRLF
            ("20B + LF + CRLF", f"{header_20}\n{chk_20}%\r\n"),
            
            # 5. Just Footer terminator? (Maybe no extra EOB after %?)
            ("19B + No EOB", f"{header_19}\n{chk_19}%"),
        ]

        for name, payload in packets:
            print(f"\n--- Sending: {name} ---")
            print(f"TX: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=2.0)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE: {decoded}")
                # If we get ANY response, we assume this is the format
                break 
            except asyncio.TimeoutError:
                print("   -> <TIMEOUT>")
            
            await asyncio.sleep(0.5)

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_final())
