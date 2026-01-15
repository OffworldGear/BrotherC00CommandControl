
import asyncio
import socket
import sys

# BROTHER SPEEDIO PROTOCOL DIAGNOSTIC TOOL
# Purpose: Identify the exact Header/Footer/Checksum combination that works.
# Status: 
#  - 19 Bytes (Strict Verified): Timed out previously.
#  - 20 Bytes (%...%): Returned Error CM7509 (Format Error).
#  - Machine EOB Setting: LF (or CR,LF?)

sys.stdout.reconfigure(encoding='utf-8')
HOST = '192.168.86.202'
PORT = 10000

def get_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def diagnose():
    print(f"🏥 Connecting to Speedio at {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print("✅ TCP Connected. Starting Fuzzing...")
        print("------------------------------------------------")

        # CANDIDATE 1: Strict 19-Byte Header (NotebookLM)
        # %CREDPLCDBDX 0000  
        h19 = "%CREDPLCDBDX 0000  "
        c19 = get_checksum(h19)
        
        # CANDIDATE 2: 20-Byte Header (Manual "Final %")
        h20 = "%CREDPLCDBDX 0000  %"
        c20 = get_checksum(h20)
        
        tests = [
            # ID, Description, Payload
            
            # 1. Strict 19: Header + LF + CS + % + (Nothing)
            ("19A", "19-Byte Strict (No EOB)", f"{h19}\n{c19}%"),
            
            # 2. Strict 19 + LF (Matches EOB=LF)
            ("19B", "19-Byte + LF", f"{h19}\n{c19}%\n"),
            
            # 3. Strict 19 + CRLF (Matches EOB=CR,LF)
            ("19C", "19-Byte + CRLF", f"{h19}\n{c19}%\r\n"),
            
            # 4. 20-Byte (%...%) (Matches Error Response)
            ("20A", "20-Byte (No EOB)", f"{h20}\n{c20}%"),
            ("20B", "20-Byte + LF", f"{h20}\n{c20}%\n"),
            ("20C", "20-Byte + CRLF", f"{h20}\n{c20}%\r\n"),
            
            # 5. 20-Byte + Fuzzed Checksum (Just in case)
            # Try 00-15 with LF
        ]
        
        # Add Fuzzed 20-byte options
        for i in range(16):
            cs = f"{i:02d}"
            # Only add if different from calculated
            if cs != c20:
                tests.append((f"20F-{cs}", f"20-Byte + Fuzz CS {cs}", f"{h20}\n{cs}%\n"))

        found_key = False
        
        for tid, doc, payload in tests:
            print(f"👉 Trying [{tid}] {doc}...")
            # print(f"   RAW: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                # Wait briefly
                data = await asyncio.wait_for(reader.read(4096), timeout=0.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                
                print(f"🎉 RESPONSE [{tid}]: {decoded}")
                
                if "CM7509" in decoded:
                    print("   -> ⚠️  CM7509: FORMAT ERROR (Header/Footer Invalid)")
                    print("       Machine saw the packet but rejected the structure.")
                    found_key = True
                elif "CM7" in decoded:
                    print(f"   -> ⚠️  Machine Error: {decoded}")
                    found_key = True
                else:
                    print("   -> 🟢 SUCCESS! Valid Data Response?")
                    found_key = True
                    
                # If we get a Format Error, it's a valuable clue but not the winner.
                # If we get successful data or a different error (like Logic Error), that's the winner.
                if "CM7509" not in decoded and "CM7" not in decoded:
                    print("🏆 GOLDEN PACKET FOUND! 🏆")
                    print(f"ID: {tid}")
                    print(f"Payload: {repr(payload)}")
                    break
                    
            except asyncio.TimeoutError:
                print("   -> ❌ Timeout")
                
            await asyncio.sleep(0.2)

        print("------------------------------------------------")
        if not found_key:
            print("❌ No valid response found in any candidate.")
        
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Fatal Error: {e}")

if __name__ == "__main__":
    asyncio.run(diagnose())
