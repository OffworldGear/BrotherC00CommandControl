
import asyncio
import sys

IP = "192.168.86.202"
PORT = 20000

async def try_packet(name, packet_bytes):
    print(f"\n--- Testing: {name} ---")
    print(f"TX Bytes: {packet_bytes}")
    try:
        reader, writer = await asyncio.open_connection(IP, PORT)
        writer.write(packet_bytes)
        await writer.drain()
        
        try:
            response = await asyncio.wait_for(reader.read(1024), timeout=2.0)
            print(f"RX: {response}")
            if b"%RRED" in response:
                print("SUCCESS!")
        except asyncio.TimeoutError:
            print("Timeout (No Response)")
        except Exception as e:
            print(f"Read Error: {e}")
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Connection Error: {e}")

async def main():
    # CONTROL: PLCD (Known Good?)
    # %CREDPLCDBDX 0000  \r\nss%
    h_plcd = b"%CREDPLCDBDX 0000  "
    chk_str_plcd = h_plcd[1:].decode() + "\r"
    s_plcd = sum(ord(c) for c in chk_str_plcd)
    chk_plcd = f"{s_plcd%16:02d}".encode()
    pkt_control = h_plcd + b"\r\n" + chk_plcd + b"%"
    await try_packet("CONTROL (PLCD BDX0000)", pkt_control)

    # -------------------------------------------------------------
    
    # CASE F: Header (00 padding), Body LF, Checksum Header Only
    # Header: %CREDPLCRBDX 000000 (19 bytes)
    # Data: \n0112\n
    # Footer: \nss%
    h_00 = b"%CREDPLCRBDX 000000"
    
    # Checksum on Header Only?
    chk_str_00 = h_00[1:].decode() + "\r" # Default guess
    s00 = sum(ord(c) for c in chk_str_00)
    chk00 = f"{s00%16:02d}".encode()
    
    # \n0112\n\nCHECK% ? 
    # User says "Data: [LF]0112[LF] Footer: [LF]ss%"
    # So: Header + \n + 0112 + \n + \n + ss + %
    pkt_f = h_00 + b"\n0112\n\n" + chk00 + b"%"
    await try_packet("F (00 padding, LF only, Header Checksum)", pkt_f)
    
    # CASE G: Valid "Spaces" Header, LF Body
    # Header: %CREDPLCRBDX 0000  
    h_sp = b"%CREDPLCRBDX 0000  "
    chk_str_sp = h_sp[1:].decode() + "\r"
    s_sp = sum(ord(c) for c in chk_str_sp)
    chk_sp = f"{s_sp%16:02d}".encode()
    
    pkt_g = h_sp + b"\n0112\n\n" + chk_sp + b"%"
    await try_packet("G (Spaces, LF only, Header Checksum)", pkt_g)

    # CASE H: Full Payload Checksum?
    # Maybe checksum covers Header + Body?
    # Let's try sum(%CREDPLCRBDX 000000\n0112\n\r) % 16?
    # This is rare for Brother, usually only Header.
    
    # CASE I: Old Style PLCD formatting but for PLCR?
    # %CREDPLCRBDX 0000  \r\n\r\nss% (Empty body implies PLCD? No PLCR needs size)
    
    # CASE J: Just \r\n everywhere (Windows/Telnet standard)
    pkt_j = h_00 + b"\r\n0112\r\n\r\n" + chk00 + b"%"
    await try_packet("J (00, CRLF, CRLF)", pkt_j)

if __name__ == "__main__":
    asyncio.run(main())
