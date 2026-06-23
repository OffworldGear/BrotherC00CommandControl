
import asyncio
import sys

# BROTHER SPEEDIO PROTOCOL BRUTE FORCER
# Target: Port 10000 & 20000
# Strategy: Permute Padding, Separators, and Terminators.

HOST = '192.168.86.202'
PORTS = [10000, 20000]

base_cmd = "%CREDPLCDBDX 0000" # 17 Chars

paddings = ["", " ", "  ", "   "] # 17, 18, 19, 20 Bytes
separators = ["", "\r", "\n", "\r\n"] # Between Header and Checksum
post_footers = ["", "\r", "\n", "\r\n"] # After Final %

sys.stdout.reconfigure(encoding='utf-8')

def calc_cs(text):
    s = sum(ord(c) for c in text)
    return f"{s % 16:02d}"

async def brute_force_port(port):
    print(f"\n🚀 STARTING BRUTE FORCE ON PORT {port}...")
    
    try:
        reader, writer = await asyncio.open_connection(HOST, port)
        print("✅ Connected.")
        
        count = 0
        
        for pad in paddings:
            header = base_cmd + pad
            
            for sep in separators:
                # Calculate Checksum
                # Theory A: Sum includes Header Only
                # Theory B: Sum includes Header + Separator
                
                # Checksum based on Header (Standard)
                cs_Standard = calc_cs(header)
                
                # Checksum based on Header + Sep (If Sep is part of message body)
                cs_Extended = calc_cs(header + sep)
                
                # Try all Checksums? Or just calculated ones + neighbors?
                # Let's try Loop 00-15 just to be safe. 
                # If we get structure right, CS is easy.
                # But if we send bad CS, we get 7509. 
                # So we MUST send CORRECT CS to get a reply.
                
                # Let's iterate 00-15.
                for i in range(16):
                    cs_val = f"{i:02d}"
                    
                    for post in post_footers:
                        # Construct Packet
                        # Format: Header + Sep + CS + % + Post
                        payload = f"{header}{sep}{cs_val}%{post}"
                        
                        desc = f"Pad={len(pad)} Sep={repr(sep)} CS={cs_val} Post={repr(post)}"
                        # print(f"[{port}] Trying: {desc}")
                        
                        writer.write(payload.encode('ascii'))
                        await writer.drain()
                        
                        # Listen fast
                        try:
                            data = await asyncio.wait_for(reader.read(1024), timeout=0.05)
                            decoded = data.decode('ascii', errors='ignore').strip()
                            
                            if decoded:
                                print(f"\n🔥 HIT ON PORT {port}!")
                                print(f"Packet: {repr(payload)}")
                                print(f"Response: {decoded}")
                                return True
                                
                        except asyncio.TimeoutError:
                            pass
                        
                        count += 1
                        if count % 100 == 0:
                            print(f".", end="", flush=True)

        writer.close()
        await writer.wait_closed()
        
    except Exception as e:
        print(f"Error on {port}: {e}")
        
    return False

async def main():
    for p in PORTS:
        if await brute_force_port(p):
            break
    print("\n🏁 Done.")

if __name__ == "__main__":
    asyncio.run(main())
