
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def probe_eob():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print("✅ Connected!")
        
        # Confirmed Strict 19-Byte Header
        # Header: %CREDPLCDBDX 0000  
        header = "%CREDPLCDBDX 0000  "
        
        # Checksum (Mod 16)
        # Sum = 1017. 1017 % 16 = 9. Checksum = "09".
        chk = "09"
        
        # Base Payload (Ends with %)
        base_payload = f"{header}\n{chk}%"
        
        # Variations of Terminators
        # If machine EOB = "CR, LF", it might WAIT for \r\n.
        # If machine EOB = "LF", it might WAIT for \n.
        # Strict Protocol says "Ends at %".
        
        variations = [
            ("Strict (No EOB)",     base_payload),
            ("EOB: CRLF (\\r\\n)",  base_payload + "\r\n"),
            ("EOB: LF (\\n)",       base_payload + "\n"),
        ]
        
        for name, payload in variations:
            print(f"\n--- Sending: {name} ---")
            print(f"TX: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=2.0)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE: {decoded}")
                print(f"   Hex: {data.hex()}")
                return # Stop on first success
            except asyncio.TimeoutError:
                print("   -> <TIMEOUT>")
                
            await asyncio.sleep(0.5)

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_eob())
