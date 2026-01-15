
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def fuzz_checksum():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Base Header (19 Bytes)
        # %CREDPLCDBDX 0000  
        header = "%CREDPLCDBDX 0000  "
        print(f"Header: '{header}' (Len: {len(header)})")
        
        # Checksum is Remainder of /16. Range 0-15.
        # Format could be using Decimal digits ("10", "15") or Hex ("0A", "0F").
        # NotebookLM said "2-digit decimal checksum".
        
        # We will try ALL 0-15 values in BOTH formats.
        
        # Ordered by likelihood: 
        # Modulo 16 of our calc (1124) is 4 -> Match 04.
        # Notebook calc (1017) is 9 -> Match 09.
        
        candidates = []
        for i in range(16):
            candidates.append(f"{i:02d}") # 00-15 (Decimal)
            candidates.append(f"{i:02X}") # 00-0F (Hex)
        
        # Unique and sorted
        candidates = sorted(list(set(candidates)))
        
        print(f"Fuzzing candidates: {candidates}")
        
        for ss in candidates:
            # Construct Payload
            # Header + LF + ss + % + CRLF
            payload = f"{header}\n{ss}%\r\n"
            
            print(f"TX: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(4096), timeout=0.8)
                resp = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE [{ss}]: {resp}")
                if "CM7509" in resp:
                    print("   -> Format Error (Bad Checksum?)")
                else:
                    print("   -> SUCCESS!")
                    break
            except asyncio.TimeoutError:
                print("   -> <TIMEOUT>")
            
            await asyncio.sleep(0.2)
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(fuzz_checksum())
