
import asyncio
import socket
import sys

# Force UTF-8
sys.stdout.reconfigure(encoding='utf-8')

HOST = '192.168.86.202'
PORT = 10000

def calc_sum(text):
    # Brother Spec: 
    # "Checksum is calculated by adding ASCII decimal values of all characters 
    #  from the % in the header to the character immediately preceding the LF in the footer."
    # "This sum is divided by 16, and the remainder is used as the checksum."
    
    total = sum(ord(c) for c in text)
    remainder = total % 16
    
    # "ss" is a 2-digit decimal?
    # Wait, remainder of 16 is 0-15. That fits in ONE hex digit.
    # But footer says "ss" (two digits).
    # Maybe it means "Sum is represented as Hex (ss)"?
    # OR maybe it means simple modulo 100?
    
    # Let's try the common industrial standard first: 2-digit HEX of the Sum % 256.
    # But user specifically said "divided by 16".
    
    # Attempt 1: Just the hex value of total % 256
    hex_val = f"{total % 256:02X}"
    return hex_val

async def probe_strict():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        
        # Header: 19 Bytes
        # % C RED PLCD 000000 01 '  ' %
        # Let's count carefully.
        # % (1)
        # C (1)
        # R E D (3)
        # P L C D (4)
        # 0 0 0 0 0 0 0 1 (8) -> Address? Wait, "s1-s8".
        # '  ' (2) -> Completion Code
        # % (1)
        # Total: 1+1+3+4+8+2+1 = 20 bytes?
        # User said "19-Byte Header".
        # Let's recount: 
        # i1(1) + c1-3(3) + f1-4(4) + s1-8(8) + r1-2(2) = 18 bytes.
        # + Start % (1) = 19 bytes.
        # + End % (1)? NO.
        # User said: "Final Byte (%): Closing symbol of the header."
        # So Header is % + 18 bytes + % ? That's 20 bytes.
        # User said "The header is composed of 19 bytes".
        # Maybe End % is INCLUDED in the count?
        # If Start(1) + Inner(18) = 19. WITHOUT End %?
        # OR Start(1) + Inner(17) + End(1)?
        
        # Let's assume the string MUST be exactly 19 chars long INCLUDING both %?
        # That would mean Inner is 17 chars.
        # 1+3+4+8+2 = 18.
        # So 1 + 18 = 19. That fits Start + Inner.
        # Where is the Closing %? 
        # "Final Byte (%): Closing symbol of the header."
        # If Header is 19 bytes, and it starts with % and ends with %, that means Inner is 17 bytes?
        # But fields are fixed width?
        
        # Let's try constructing strict message without the final % in the count?
        # Payload: "%CREDPLCD00000001  " (19 chars)
        # Then append "%" ?
        
        # Let's try: "%CREDPLCD00000001  %" (20 chars)
        
        # Let's try sending "Protocol Type 1" (Simple) just to get ANY response first?
        # User said "Type 1 is used for basic data transfer".
        # Output Request: % S <Data Name> ; [Data] %
        # Try: "%SPOS.....;%" or similar?
        
        # Back to Type 2:
        # Let's try one commonly successful buffer from other open source Brother drivers:
        # "%CREDPLCD010000,0006" -> 20 chars?
        
        # Let's stick to the checksum Logic.
        # Data Portion start with LF.
        
        header = "%CREDPLCD00000001  %" # 20 chars
        checksum_source = header # "From % in header..."
        
        s = sum(ord(c) for c in checksum_source)
        ss = f"{s % 256:02X}" # Standard Checksum
        
        payload = f"{header}\n{ss}%"
        
        print(f"Sending: {repr(payload)}")
        writer.write(payload.encode('ascii'))
        await writer.drain()
        
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=3.0)
            print(f"Response: {data.decode('ascii', errors='ignore')}")
        except asyncio.TimeoutError:
            print("Response: <TIMEOUT>")
            
        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe_strict())
