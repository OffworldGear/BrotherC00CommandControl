import asyncio
import sys

# PROBE FUNCTIONAL CODES
# Purpose: Test if Port 10000 rejects PLCD and requires NC__ (or similar)
#          Test if Port 20000 requires PLCD

HOST = '192.168.86.202'

# 1. Commands
# Format: %C + TYPE(3) + FUNC(4) + ARG(8) + Padding(2)
# Total 19 Bytes Header

cmds = [
    # NC Commands (likely for Port 10000)
    {
        "name": "NC_Pos_Read",
        "header": "%CREDNC__POS 0000  ", # Read Position? (Guessing FUNC=NC__)
        # Manual check: usually FUNC is mandatory. 
        # Common Brother Funcs: "NC  "? "MAC "? 
        # Let's try "OPNO" (Operation Number) which is effectively "Program No"
        # Often: %COPNO            (Arg empty?)
        "header_alt": "%COPNO              " # 19 chars: %COPNO + 14 spaces? 
        # Wait, %C (2) + OPNO (4) = 6. 19-6 = 13 spaces.
    },
    {
        "name": "NC_Status",
        "header": "%CREDNC__STS 0000  " 
    },
    
    # PLC Commands (likely for Port 20000)
    {
        "name": "PLC_BDX (Base)",
        "header": "%CREDPLCDBDX 0000  "
    }
]

# Checksum Modes
def calc_checksum_repo(text):
    # Repo Logic: Header[1:] + \r -> Sum % 16
    body = text[1:] if text.startswith("%") else text
    body += "\r" 
    s = sum(ord(c) for c in body)
    return f"{s % 16:02d}"

async def probe_port(port, label):
    print(f"\n--- Probing {label} Port {port} ---")
    try:
        reader, writer = await asyncio.open_connection(HOST, port)
        print(f"Connected to {port}")
        
        # Test 1: PLC Command (what we've been doing)
        # Using REPO CHECKSUM (most likely to work if logic was correct)
        
        # Payload 1: The Standard PLC Poll
        h = "%CREDPLCDBDX 0000  "
        chk = calc_checksum_repo(h)
        payload = f"{h}\r\n{chk}%"
        
        print(f"[{port}] Sending PLC BDX: {repr(payload)}")
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
            print(f"[{port}] RESPONSE (PLC): {data.decode('ascii', errors='ignore')}")
        except asyncio.TimeoutError:
            print(f"[{port}] Silence on PLC Command.")
            
        await asyncio.sleep(0.5)
        
        # Test 2: Generic NC Command (OPNO - Program Number)
        # Format: %COPNO(4) + Arg(8) + Pad(3)? -> 2+4+8+3 = 17?
        # Let's try strict 19 byte header for OPNO
        # %C (2)
        # OPNO (4)
        # Arg (8) -> "        "
        # Pad (5) -> "     "
        # Total 19
        h2 = "%COPNO        00000" # Guessing padding
        # Let's try the implementation_plan style or existing code?
        # Actually, let's just try "RED" "NC  " "STS 0000"
        h3 = "%CREDNC  STS 0000  "
        chk3 = calc_checksum_repo(h3)
        payload3 = f"{h3}\r\n{chk3}%"
        
        print(f"[{port}] Sending NC STS: {repr(payload3)}")
        writer.write(payload3.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
            print(f"[{port}] RESPONSE (NC): {data.decode('ascii', errors='ignore')}")
        except asyncio.TimeoutError:
             print(f"[{port}] Silence on NC Command.")

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"[{port}] Error: {e}")

async def main():
    await probe_port(10000, "NC")
    await probe_port(20000, "PLC")

if __name__ == "__main__":
    asyncio.run(main())
