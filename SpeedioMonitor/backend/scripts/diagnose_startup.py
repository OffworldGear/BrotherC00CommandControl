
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

async def diagnose_port(port):
    print(f"\n========================================")
    print(f"🏥 Connecting to Speedio at {HOST}:{port}...")
    print(f"========================================")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, port)
        print(f"✅ TCP Connected to {port}. Starting Fuzzing...")
        
        # CANDIDATE 1: Strict 19-Byte Header (NotebookLM)
        h19 = "%CREDPLCDBDX 0000  "
        c19 = get_checksum(h19)
        
        # CANDIDATE 2: 20-Byte Header (Manual "Final %")
        h20 = "%CREDPLCDBDX 0000  %"
        c20 = get_checksum(h20)
        
        tests = [
            ("19A", "19-Byte Strict (No EOB)", f"{h19}\n{c19}%"),
            ("19B", "19-Byte + LF", f"{h19}\n{c19}%\n"),
            ("19C", "19-Byte + CRLF", f"{h19}\n{c19}%\r\n"),
            ("20A", "20-Byte (No EOB)", f"{h20}\n{c20}%"),
            ("20B", "20-Byte + LF", f"{h20}\n{c20}%\n"),
            ("20C", "20-Byte + CRLF", f"{h20}\n{c20}%\r\n"),
        ]
        
        # Add Fuzzed Checksums (00-15)
        # We try this for BOTH 19-byte and 20-byte headers, because if our calc is wrong, Fuzzing will find it.
        for i in range(16):
            cs = f"{i:02d}"
            
            # Fuzz 19-Byte (Try with both LF and CRLF)
            # 19-Byte + LF + FuzzCS
            tests.append((f"19F-{cs}-LF", f"19-Byte + LF + CS{cs}", f"{h19}\n{cs}%\n"))
            # 19-Byte + CRLF + FuzzCS
            tests.append((f"19F-{cs}-CRLF", f"19-Byte + CRLF + CS{cs}", f"{h19}\n{cs}%\r\n"))
            
            # Fuzz 20-Byte
            if cs != c20: 
                tests.append((f"20F-{cs}", f"20-Byte + LF + CS{cs}", f"{h20}\n{cs}%\n"))

        found_key = False
        
        for tid, doc, payload in tests:
            print(f"👉 [{port}] Trying [{tid}] {doc}...")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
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
                
                if "CM7509" not in decoded and "CM7" not in decoded:
                    print("🏆 GOLDEN PACKET FOUND! 🏆")
                    print(f"PORT: {port}")
                    print(f"ID: {tid}")
                    print(f"Payload: {repr(payload)}")
                    return True
                    
            except asyncio.TimeoutError:
                print("   -> ❌ Timeout")
                
            await asyncio.sleep(0.1)

        print(f"❌ No valid response on Port {port}.")
        writer.close()
        await writer.wait_closed()
        return False
        
    except Exception as e:
        print(f"Port {port} Error: {e}")
        return False

async def diagnose():
    # Try NC Port then PLC Port
    if await diagnose_port(10000):
        return
    await diagnose_port(20000)

if __name__ == "__main__":
    asyncio.run(diagnose())
