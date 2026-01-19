import asyncio
import sys

# SLOW SAFE FUZZER - PORT 20000 EDITION
HOST = '192.168.86.202'
PORT = 20000  # <--- CHANGED TO PLC PORT

base_cmd = "%CREDPLCDBDX 0000" # 17 Chars

# Variations to test
variations = [
    # 1. Confirmed Settings Focus (LF)
    ("17 Bytes (No Pad)", "", "\n"),
    ("18 Bytes (1 Space)", " ", "\n"),
    ("19 Bytes (2 Space)", "  ", "\n"),
    ("20 Bytes (3 Space)", "   ", "\n"),
    ("20 Bytes (Ext %)",   "  %", "\n"),
    
    # 2. Windows-Safe Focus (CRLF)
    ("19 Bytes + CRLF",   "  ", "\r\n"),
    ("20 Bytes + CRLF",   "  %", "\r\n"),
    
    # 3. Legacy / No Header (Just in case)
    ("Legacy No Header", "NO_HEADER", "\n"),
    ("Legacy No Header CRLF", "NO_HEADER", "\r\n"),
]

def get_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def slow_fuzz_20000():
    print(f"\nStarting SLOW SAFE FUZZ on {HOST}:{PORT}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print(" Connected.")
        
        for name, pad, term in variations:
            if "No Header" in name:
                # Special Case: Send just the command without %C... header wrapper
                # Try a simple read command like R0000 or X0000?
                # Let's try the raw BDX command just in case it works without wrapping
                # But typically legacy is "R0000" not "BDX". 
                # Let's stick to the structured fuzz first, but maybe raw "BDX 0000" + term?
                payload = f"BDX 0000{term}"
            else:
                # Standard Protocol 2
                header = base_cmd + pad
                chk = get_checksum(header)
                payload = f"{header}{term}{chk}%"
            
            print(f"Testing: {name}")
            print(f"   Payload: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            # Listen
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=0.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f" RESPONSE: {decoded}")
                print(f" Valid Format Found: {name}")
                return True
            except asyncio.TimeoutError:
                print("   -> (Silence)")
            
            # SAFETY SLEEP
            await asyncio.sleep(0.5)
            
        writer.close()
        await writer.wait_closed()
        print("All variations failed (Silence).")
        
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == "__main__":
    asyncio.run(slow_fuzz_20000())
