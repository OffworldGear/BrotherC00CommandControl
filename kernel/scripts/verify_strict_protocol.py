
import asyncio
import sys

# PRECISION PROBE (Confirmed Settings)
# Machine Settings: Header=1, Checksum=1, EOB=LF
# Target Packet: 19-Byte Header + LF + Checksum + %

HOST = '192.168.86.202'
PORT = 10000 # Trying NC port first

def get_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def verify_strict():
    print(f"\nSending PRECISION PACKET to {HOST}:{PORT}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print(" Connected.")
        
        # 1. HEADER (19 Bytes)
        # % C RED PLCD BDX 0000 [space] [space]
        header = "%CREDPLCDBDX 0000  "
        
        # 2. SEPARATOR (LF per confirmed setting)
        sep = "\n"
        
        # 3. CHECKSUM
        # Sum of HEADER ONLY (Standard Type 2)
        chk = get_checksum(header)
        
        # 4. FOOTER
        footer = "%"
        
        # Assemble
        payload = f"{header}{sep}{chk}{footer}"
        
        print(f"   Payload: {repr(payload)}")
        print(f"   Structure: [Head:19] [LF] [CS:{chk}] [%]")
        
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        # Read
        try:
            data = await asyncio.wait_for(reader.read(4096), timeout=3.0)
            decoded = data.decode('ascii', errors='ignore').strip()
            print(f" RESPONSE: {decoded}")
            return True
        except asyncio.TimeoutError:
            print("   -> Timeout (No Response)")
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == "__main__":
    asyncio.run(verify_strict())
