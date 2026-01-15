
import asyncio
import random
import socket

# STRICT PROTOCOL TYPE 2 SIMULATOR
# Matches the behavior we discovered:
# 1. Header: 20 Bytes (%...%)
# 2. Terminator: LF (\n) - Assumes EOB=LF based on manual match
# 3. Checksum: Sum(Header) % 16 (Decimal 00-15)

HOST = '127.0.0.1'
PORT_NC = 10000
PORT_PLC = 20000

def calc_checksum(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def handle_nc_client(reader, writer):
    addr = writer.get_extra_info('peername')
    print(f"[Mock NC] Client connected from {addr}")
    
    buffer = ""
    
    try:
        while True:
            chunk = await reader.read(1024)
            if not chunk:
                break
                
            buffer += chunk.decode('ascii', errors='ignore')
            
            # Process complete packets (Split by %)
            # Packet: %HEADER% \n CS %
            while "%" in buffer:
                # Naive split for simulation
                pass
                # Better: Look for \n
                if "\n" in buffer:
                    # Try to parse strict format
                    # e.g. %CREDPLCDBDX 0000  %\n09%
                    line, rest = buffer.split('\n', 1)
                    
                    # Line 1: Header (19 Bytes)
                    # Line 2: Checksum (2 bytes) + % (1 byte)
                    
                    # Look for 19-byte Header from connection_manager.py
                    # TX: '%CREDPLCDBDX 0000  \n09%'
                    
                    if "%CREDPLCDBDX 0000  " in line:
                        # Respond with X-Axis Data
                        # Response: %RREDPLCDBDX 0000  % \n [DATA] \n [CS]%
                        
                        header_resp = "%RREDPLCDBDX 0000  %"
                        # Data: "123456,0" (Low, High) -> 123456 microns = 123.456mm
                        val_low = random.randint(100000, 500000)
                        val_high = 0
                        if random.random() > 0.95: val_low = -val_low # Negative test
                        
                        data_body = f"{val_low},{val_high}"
                        
                        # Full Body for Checksum calc?
                        # Manual: "Sum values from % in header to char before LF in footer"
                        # Footer is LF ss %
                        # So Sum = Header + LF + Data
                        
                        content = f"{header_resp}\n{data_body}"
                        chk = calc_checksum(content)
                        
                        full_resp = f"{content}\n{chk}%"
                        
                        print(f"[Mock] Sending: {repr(full_resp)}")
                        writer.write(full_resp.encode('ascii'))
                        await writer.drain()
                        
                        buffer = rest
                        continue
                    
                    # Remove processed line
                    buffer = rest
                else:
                    break

            await asyncio.sleep(0.01)
            
    except Exception as e:
        print(f"[Mock NC] Error: {e}")
    finally:
        writer.close()

async def main():
    server_nc = await asyncio.start_server(handle_nc_client, HOST, PORT_NC)
    print(f"STRICT Mock Speedio Running on {HOST}:{PORT_NC}")
    async with server_nc:
        await server_nc.serve_forever()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nMock Machine Stopped")
