
import asyncio
import socket

# Brother C00 Type 2 Protocol Implementation (Final)
# Port: 10000 (NC)
# Header: 19 Bytes: % C RED PLCD s1-s8 r1-r2 
# Checksum: Sum(Header) % 16 (02d)
# Footer: \n ss %

class SpeedioConnection:
    def __init__(self, ip="192.168.86.202", nc_port=10000, plc_port=20000):
        self.ip = "192.168.86.202" # Reverted to Real Machine IP
        self.nc_port = nc_port 
        self.plc_port = plc_port
        self.connected = False
        self.last_error = None
        self.writer = None
        self.reader = None
        
        self.state = {
            "status": "Disconnected",
            "pos": {"x": 0.0, "y": 0.0, "z": 0.0, "a": 0.0},
            "load": {"spindle_rpm": 0, "spindle_load": 0},
            "machine": {"program": "----", "mode": "----"},
            "debug_log": []
        }

    def log(self, msg):
        print(msg)
        self.state["debug_log"].append(msg)
        if len(self.state["debug_log"]) > 50:
            self.state["debug_log"].pop(0)

    async def connect_loop(self):
        while True:
            if not self.connected:
                self.log(f"🔌 Connecting to Speedio (NC) at {self.ip}:{self.nc_port}...")
                try:
                    self.reader, self.writer = await asyncio.open_connection(self.ip, self.nc_port)
                    self.connected = True
                    self.state["status"] = "Connected"
                    self.log("✅ Speedio Connected!")
                except Exception as e:
                    self.connected = False
                    self.last_error = str(e)
                    self.state["status"] = "Error"
                    self.log(f"❌ Connection Failed: {e}")
                    await asyncio.sleep(5)
            await asyncio.sleep(1)

    async def disconnect(self):
        if self.writer:
            self.writer.close()
            try: await self.writer.wait_closed()
            except: pass

    async def send_command(self, cmd_type="RED", func="PLCD", arg="BDX 0000"):
        if not self.writer: return None
        try:
            # Header Construction (Strict 19 Bytes per Manual)
            # % (1)
            # i (1) -> C
            # c (3) -> RED
            # f (4) -> PLCD
            # s (8) -> arg (e.g. "BDX 0000")
            # r (2) -> "  " (Spaces)
            
            # Format: %CREDPLCDBDX 0000  
            arg_padded = f"{arg:<8}"[:8]
            header = f"%C{cmd_type}{func}{arg_padded}  "
            
            # Checksum Calculation
            # Sum of 19 bytes % 16
            s = sum(ord(c) for c in header)
            chk = f"{s % 16:02d}"
            
            # Payload Construction
            # Header + LF + ss + %
            # NO Extra CRLF (per User/NotebookLM specific warning)
            payload = f"{header}\n{chk}%"
            
            self.log(f"TX: {repr(payload)}")
            
            self.writer.write(payload.encode('ascii'))
            await self.writer.drain()
            
            # 4. Read Response
            try:
                data = await asyncio.wait_for(self.reader.read(4096), timeout=1.0)
                decoded = data.decode('ascii', errors='ignore').strip()
                self.log(f"RX: {decoded}")
                return decoded
            except asyncio.TimeoutError:
                return None
        except Exception as e:
            self.log(f"Cmd Error: {e}")
            self.connected = False
            return None
    p_bdx_lock = asyncio.Lock()

    def parse_bdx_response(self, resp_str):
        if not resp_str: return None
        
        # Check for error codes
        if "%" in resp_str and "CM7" in resp_str:
            self.log(f"Machine Error: {resp_str}")
            return None
            
        try:
            # Expected Format:
            # Line 1: %R...% (Header)
            # Line 2: val1,val2,val3... (Data)
            # Line 3: ...% (Footer)
            
            lines = resp_str.split('\n')
            data_line = None
            
            # Find the line with commas or digits that isn't the header/footer
            for line in lines:
                clean = line.strip()
                if not clean.startswith('%') and (',' in clean or clean.replace('-','').isdigit()):
                    data_line = clean
                    break
            
            if not data_line: return None
            
            # Parse Integers
            vals = [int(x) for x in data_line.split(',')]
            return vals
            
        except ValueError:
             self.log(f"Parse Error: {resp_str}")
             return None

    def combine_32bit(self, low, high):
        return (high << 16) | (low & 0xFFFF)

    async def data_polling_loop(self):
        while True:
            if self.connected and self.writer:
                try:
                    # Poll X Axis (BDX000-001)
                    resp = await self.send_command(arg="BDX 0000")
                    
                    if resp:
                        vals = self.parse_bdx_response(resp)
                        if vals and len(vals) >= 2:
                            # Assuming Val 0 = Low, Val 1 = High
                            raw_x = self.combine_32bit(vals[0], vals[1])
                            
                            # Unit conversion? Typically microns (0.001mm)
                            # Let's assume microns for now based on typical CNC
                            pos_x = raw_x / 1000.0
                            
                            self.state["pos"]["x"] = pos_x
                            # self.log(f"Updated X: {pos_x}")
                except Exception as e:
                    self.log(f"Poll Error: {e}")
                   
                await asyncio.sleep(0.1) # Fast poll for smoothness
            else:
                 await asyncio.sleep(1)

    def get_latest_state(self):
        return self.state
