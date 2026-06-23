import asyncio
import sys

# CHECKSUM FUZZER
# Target: Port 20000 (PLC)
# Packet: Standard 19-Byte Header + LF
# Variable: Checksum Calculation

HOST = '192.168.86.202'
PORT = 20000

# Base Header (19 Bytes)
# % (1) + C (1) + RED (3) + PLCD (4) + BDX 0000 (8) + Spaces (2)
base_header = "%CREDPLCDBDX 0000  "

algorithms = [
    ("Sum % 256 (Hex)", "HEX_256"),
    ("Sum % 100 (Dec)", "DEC_100"),
    ("Sum % 16 (Dec) [Current]", "DEC_16"),
    ("Sum % 256 (Hex) - Excl Start %", "HEX_256_NO_START"),
]

def calculate_checksum(text, algo):
    # Determine bytes to sum
    if "NO_START" in algo:
        data = text[1:] if text.startswith('%') else text
    else:
        data = text

    s = sum(ord(c) for c in data)
    
    if "HEX_256" in algo:
        return f"{s % 256:02X}"
    elif "DEC_100" in algo:
        return f"{s % 100:02d}"
    elif "DEC_16" in algo:
        return f"{s % 16:02d}"
    
    return "00"

async def fuzz_checksums():
    print(f"\nStarting CHECKSUM FUZZ on {HOST}:{PORT}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print(" Connected.")
        
        # We will test each algo with LF terminator
        term = "\n" 
        
        for name, algo in algorithms:
            # Construct
            # Should we include terminator in checksum? 
            # Protocol usually: Checksum of (Header + EOB) ???
            # Or Checksum of (Header) then EOB?
            # Let's try BOTH for each algo.
            
            # Variant A: Checksum covers Header ONLY
            chk_A = calculate_checksum(base_header, algo)
            payload_A = f"{base_header}{term}{chk_A}%"
            
            print(f"Testing: {name} (Header Only)")
            print(f"   Payload: {repr(payload_A)}")
            writer.write(payload_A.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=0.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f" RESPONSE: {decoded}")
                print(f" Valid Format Found: {name} (Header Only)")
                return True
            except asyncio.TimeoutError:
                print("   -> (Silence)")
            
            await asyncio.sleep(0.2)

            # Variant B: Checksum covers Header + Terminator
            header_term = base_header + term
            chk_B = calculate_checksum(header_term, algo)
            payload_B = f"{base_header}{term}{chk_B}%"
            
            print(f"Testing: {name} (Header + Term)")
            print(f"   Payload: {repr(payload_B)}")
            writer.write(payload_B.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=0.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f" RESPONSE: {decoded}")
                print(f" Valid Format Found: {name} (Header + Term)")
                return True
            except asyncio.TimeoutError:
                print("   -> (Silence)")
            
            await asyncio.sleep(0.2)
            
        writer.close()
        await writer.wait_closed()
        print("All checksums failed.")
        
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == "__main__":
    asyncio.run(fuzz_checksums())
