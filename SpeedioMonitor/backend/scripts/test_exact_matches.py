import asyncio
import sys

# EXACT MATCH & LEGACY TESTER
# Purpose: Test the "Repo Logic" Checksum with different Commands
#          Test Legacy (No Header)
# Targets: Port 10000 & 20000

HOST = '192.168.86.202'

def calc_repo_checksum(header):
    # Logic from connection_manager.py
    # header[1:] + "\r" -> Sum % 16
    body = header[1:] if header.startswith("%") else header
    body += "\r" 
    s = sum(ord(c) for c in body)
    return f"{s % 16:02d}"

async def send_packet(writer, payload, label):
    print(f"   [TX] {label}: {repr(payload)}")
    writer.write(payload.encode('ascii'))
    await writer.drain()

async def read_response(reader):
    try:
        data = await asyncio.wait_for(reader.read(1024), timeout=1.0)
        decoded = data.decode('ascii', errors='ignore').strip()
        print(f"   [RX] RESPONSE: {decoded}")
        return True
    except asyncio.TimeoutError:
        print("   [RX] (Silence)")
        return False

async def probe_port(port):
    print(f"\n=== PROBING PORT {port} ===")
    try:
        reader, writer = await asyncio.open_connection(HOST, port)
        print("Connected.")

        # TEST 1: Strict Repo Logic with BDX 0000
        # Header: %CREDPLCDBDX 0000  
        h1 = "%CREDPLCDBDX 0000  "
        chk1 = calc_repo_checksum(h1)
        p1 = f"{h1}\r\n{chk1}%"
        await send_packet(writer, p1, "Repo_BDX_0000")
        if await read_response(reader): return

        # TEST 2: Strict Repo Logic with X 0000 (Simpler Command)
        # Header: %CREDPLCDX 0000    
        # Note: X is 1 char, so Arg needs padding.
        # "X 0000" is 6 chars. + 2 spaces padding = 8.
        h2 = "%CREDPLCDX 0000    "
        chk2 = calc_repo_checksum(h2)
        p2 = f"{h2}\r\n{chk2}%"
        await send_packet(writer, p2, "Repo_X_0000")
        if await read_response(reader): return

        # TEST 3: Legacy (No Header) - Raw Text
        # Just "X0000" + CRLF
        p3 = "X0000\r\n"
        await send_packet(writer, p3, "Legacy_X0000")
        if await read_response(reader): return
        
        # TEST 4: Legacy with Read Command "R0000"
        p4 = "R0000\r\n"
        await send_packet(writer, p4, "Legacy_R0000")
        if await read_response(reader): return

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

async def main():
    await probe_port(20000) # Likely correct for Data
    await probe_port(10000) # Likely correct for NC

if __name__ == "__main__":
    asyncio.run(main())
