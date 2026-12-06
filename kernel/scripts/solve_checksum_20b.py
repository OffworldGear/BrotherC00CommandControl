
import asyncio
import socket
import sys

# Force UTF-8
sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

async def solve_20b():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print("✅ Connected!")
        
        # 20-Byte Header (Matches "Final Header Byte %" in Manual)
        # % C RED PLCD BDX 0000 <2 spaces> %
        header = "%CREDPLCDBDX 0000  %" 
        
        # We will iterate 0-15 (Mod 16)
        # And try both LF and CRLF terminators
        
        candidates = [f"{i:02d}" for i in range(16)] # 00-15 Decimal
        
        terminators = [
            ("\r\n", "CRLF"),
            ("\n", "LF")
        ]
        
        for term_str, term_name in terminators:
            print(f"\n--- Testing Terminator: {term_name} ---")
            
            for ss in candidates:
                # Payload: Header + LF + ss + % + Terminator
                payload = f"{header}\n{ss}%{term_str}"
                
                # print(f"TX ({ss}): {repr(payload)}")
                
                writer.write(payload.encode('ascii'))
                await writer.drain()
                
                try:
                    data = await asyncio.wait_for(reader.read(4096), timeout=0.25)
                    resp = data.decode('ascii', errors='ignore').strip()
                    print(f"🎉 RESPONSE [Chk={ss}, Term={term_name}]: {resp}")
                    
                    if "CM7" not in resp:
                         print("   -> 🟢 SUCCESS 🟢")
                         return
                    else:
                         print("   -> 🔴 Error Code (Good sign!)")
                         
                except asyncio.TimeoutError:
                    # print("   -> .")
                    pass
                    
                await asyncio.sleep(0.1)

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(solve_20b())
