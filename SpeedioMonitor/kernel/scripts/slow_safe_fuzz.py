
import asyncio
import sys

# SLOW SAFE FUZZER
# Target: Port 10000
# Speed: 1 packet per 0.5 seconds (Safe)
# Variations: Header Padding & Termination

HOST = '192.168.86.202'
PORT = 10000

base_cmd = "%CREDPLCDBDX 0000" # 17 Chars

# Variations to test
# (Description, Padding String, terminator)
variations = [
    # 1. Confirmed Settings Focus (LF)
    ("17 Bytes (No Pad)", "", "\n"),
    ("18 Bytes (1 Space)", " ", "\n"),
    ("19 Bytes (2 Space)", "  ", "\n"),
    ("20 Bytes (3 Space)", "   ", "\n"),
    ("20 Bytes (Ext %)",   "  %", "\n"),
    
    # 2. Windows-Safe Focus (CRLF) - Just in case EOB=LF allows CR
    ("19 Bytes + CRLF",   "  ", "\r\n"),
    ("20 Bytes + CRLF",   "  %", "\r\n"),
]

def get_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def slow_fuzz():
    print(f"\nStarting SLOW SAFE FUZZ on {HOST}:{PORT}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print(" Connected.")
        
        for name, pad, term in variations:
            # Construct
            header = base_cmd + pad
            chk = get_checksum(header)
            
            payload = f"{header}{term}{chk}%"
            
            print(f"Testing: {name}")
            print(f"   Structure: [{len(header)}B] + {repr(term)} + CS{chk}")
            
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
    asyncio.run(slow_fuzz())
