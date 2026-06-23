
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def get_checksum_mod16(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def probe_command_args():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print("✅ Connected!")
        
        # We know:
        # Port 10000 is correct (Notebook confirmed).
        # Header Format is correct (CM7532 means "I understood, but can't do").
        # Checksum (Mod16) is correct.
        
        # The Problem: "BDX 0000" might be semantically wrong.
        
        # Variations of the 8-char Argument (s1-s8)
        args_to_test = [
            # 1. Exact Notebook: "BDX 0000" (Caused CM7532)
            "BDX 0000",
            
            # 2. No Space?
            "BDX00000",
            
            # 3. Numeric (Bank/Addr)?
            "00000001",
            "00000000",
            
            # 4. Spindle Address (BDX098)
            "BDX 0098",
            "BDX00098",
            
            # 5. Type 1 Style (Just name?)
            "WKCNTR  ",
            
            # 6. Comma separated? (Common in Type 2 data)
            "BDX0,1  ",
            
            # 7. Just "PLCD" empty?
            "        ",
        ]

        for arg in args_to_test:
            # Construct Strict Packet
            # Header: % C RED PLCD [ARG] r r 
            arg_padded = f"{arg:<8}"[:8]
            header = f"%CREDPLCD{arg_padded}  "
            chk = get_checksum_mod16(header)
            payload = f"{header}\n{chk}%"
            
            print(f"\n--- Sending Arg: '{arg_padded}' ---")
            print(f"TX: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                # Wait for response
                data = await asyncio.wait_for(reader.read(4096), timeout=1.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f"🎉 RESPONSE: {decoded}")
                
                if "CM7532" in decoded:
                    print("   -> Error: Execution Impossible")
                elif "CM7509" in decoded:
                    print("   -> Error: Format Error")
                elif "%R" in decoded:
                    print("   -> SUCCESS!")
                    break
                    
            except asyncio.TimeoutError:
                print("   -> <TIMEOUT>")
                
            await asyncio.sleep(0.5)

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_command_args())
