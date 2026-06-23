import asyncio
import sys

# RESTORE CONNECTION FUZZER
# Target: Port 20000 (PLC)
# Purpose: Test "Repo Logic" vs "Standard Logic"

HOST = '192.168.86.202'
PORT = 20000

base_cmd = "%CREDPLCDBDX 0000" # 17 Chars

# Profiles
profiles = [
    {
        "name": "Repo_Logic_CRLF (Current Code)",
        "padding": "  ", # 19 Bytes
        "term": "\r\n",
        "checksum_mode": "REPO_SPECIAL", # Exclude %, add \r, % 16
        "algo": "DEC_16"
    },
    {
        "name": "Repo_Logic_LF",
        "padding": "  ",
        "term": "\n",
        "checksum_mode": "REPO_SPECIAL", 
        "algo": "DEC_16"
    },
    {
        "name": "Standard_19B_Hex256",
        "padding": "  ",
        "term": "\n",
        "checksum_mode": "STANDARD", # Include all
        "algo": "HEX_256"
    },
    {
        "name": "Standard_20B_Hex256",
        "padding": "   ",
        "term": "\n",
        "checksum_mode": "STANDARD",
        "algo": "HEX_256"
    },
    {
        "name": "Standard_19B_Dec16",
        "padding": "  ",
        "term": "\n",
        "checksum_mode": "STANDARD",
        "algo": "DEC_16"
    }
]

def calculate_checksum(text, logic_mode, algo):
    if logic_mode == "REPO_SPECIAL":
        # Repo Logic: Header[1:] + \r
        # Wait, if text starts with %, skip it.
        body = text[1:] if text.startswith("%") else text
        body += "\r" 
        s = sum(ord(c) for c in body)
    else:
        # Standard: Checksum of Header
        s = sum(ord(c) for c in text)
        
    if algo == "HEX_256":
        return f"{s % 256:02X}"
    elif algo == "DEC_16":
        return f"{s % 16:02d}"
    return "00"

async def restore_connection():
    print(f"\nStarting RESTORE CONNECTION test on {HOST}:{PORT}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, PORT)
        print(" Connected.")
        
        for p in profiles:
            header = base_cmd + p["padding"]
            
            chk = calculate_checksum(header, p["checksum_mode"], p["algo"])
            
            payload = f"{header}{p['term']}{chk}%"
            
            if p["term"] == "\n" and "CRLF" not in p["term"]:
                 # Ensure we don't accidentally send \r\n if specific \n requested
                 # Python f-string handles \n as LF.
                 pass

            print(f"Testing: {p['name']}")
            print(f"   Payload: {repr(payload)}")
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            try:
                data = await asyncio.wait_for(reader.read(1024), timeout=0.5)
                decoded = data.decode('ascii', errors='ignore').strip()
                print(f" RESPONSE: {decoded}")
                print(f" Valid Format Found: {p['name']}")
                return True
            except asyncio.TimeoutError:
                print("   -> (Silence)")
            
            await asyncio.sleep(0.5)
            
        writer.close()
        await writer.wait_closed()
        print("All profiles failed.")
        
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == "__main__":
    asyncio.run(restore_connection())
