
import asyncio
import socket
import sys

sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'

def get_checksum_mod16(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def probe_ports_final():
    # Candidates for Arguments
    # 1. NotebookLM: "BDX 0000"
    # 2. Standard:   "BDX000  "
    
    # Candidates for EOB (assuming user might have either setting)
    # A. \r\n (CRLF) - Safest if EOB=CRLF
    # B. \n (LF)     - If EOB=LF
    
    headers = [
        ("%CREDPLCDBDX 0000  ", "Notebook Arg"),
        ("%CREDPLCDBDX000    ", "Standard Arg")
    ]
    
    terminators = [
        ("\r\n", "CRLF"),
        ("\n",   "LF")
    ]
    
    ports = [10000, 20000]
    
    for port in ports:
        print(f"\n==========================================")
        print(f"Testing PORT {port}...")
        try:
            reader, writer = await asyncio.open_connection(HOST, port)
            print(f"✅ Connected to {port}")
            await asyncio.sleep(0.5)
            
            for h_str, h_name in headers:
                chk = get_checksum_mod16(h_str)
                
                for term_str, term_name in terminators:
                    # Construct: Header + LF(Footer) + ss + % + Terminator
                    payload = f"{h_str}\n{chk}%{term_str}"
                    
                    print(f"TX ({h_name} + {term_name}): {repr(payload)}")
                    writer.write(payload.encode('ascii'))
                    await writer.drain()
                    
                    try:
                        data = await asyncio.wait_for(reader.read(4096), timeout=1.5)
                        resp = data.decode('ascii', errors='ignore').strip()
                        print(f"🎉 RESPONSE: {resp}")
                        return # Stop everything, we found it!
                    except asyncio.TimeoutError:
                        print("   -> <TIMEOUT>")
                        
                    await asyncio.sleep(0.2)
                    
            writer.close()
            await writer.wait_closed()
            
        except Exception as e:
            print(f"❌ Connection Fail: {e}")

if __name__ == "__main__":
    asyncio.run(probe_ports_final())
