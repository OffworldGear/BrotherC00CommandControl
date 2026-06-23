
import asyncio
import socket
import json
import os
import time
import traceback
import sqlite3
import datetime

# Brother C00 Type 2 Protocol Implementation (Dual Port)
# NC Port: 10000 (Programs, Tools, Alarms)
# PLC Port: 20000 (Realtime IO, BDX, X, Y)

class SpeedioConnection:
    def __init__(self, ip="192.168.86.202", nc_port=10000, plc_port=20000):
        self.ip = "192.168.86.202"
        self.nc_port = nc_port
        self.plc_port = plc_port
        
        self.nc_connected = False
        self.plc_connected = False
        self.running = True
        
        # Connection pairs
        self.nc_reader = None
        self.nc_writer = None
        self.plc_reader = None
        self.plc_writer = None
        
        self.last_error = None
        
        # Load Signal Map
        self.signals = {}
        try:
            config_path = os.path.join(os.path.dirname(__file__), "signal_map.json")
            with open(config_path, "r") as f:
                self.signals = json.load(f)
            
            sig_count = len(self.signals.get("signals", {}))
            print(f"Loaded {sig_count} signals from map.")
        except Exception as e:
            print(f"Failed to load signal map: {e}")
        
        self.state = {
            "status": "Disconnected",
            "pos": {"x": 0.0, "y": 0.0, "z": 0.0, "a": 0.0},
            "load": {"spindle_rpm": 0, "spindle_load": 0}, 
            "machine": {"program": "----", "mode": "----"},
            "debug_log": []
        }
        
        self.db_path = os.path.join(os.path.dirname(__file__), "speedio_log.db")
        self._init_db()

    def _init_db(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS machine_state_log (
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        status TEXT,
                        program_number TEXT,
                        mode TEXT,
                        spindle_rpm INTEGER,
                        spindle_load REAL,
                        pos_x REAL,
                        pos_y REAL,
                        pos_z REAL
                    )
                ''')
                conn.commit()
        except Exception as e:
            print(f"Failed to initialize SQLite DB: {e}")

    def log_state_to_db(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO machine_state_log (
                        status, program_number, mode, spindle_rpm, spindle_load,
                        pos_x, pos_y, pos_z
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    self.state.get("status", ""),
                    self.state.get("machine", {}).get("program", ""),
                    self.state.get("machine", {}).get("mode", ""),
                    self.state.get("load", {}).get("spindle_rpm", 0),
                    self.state.get("load", {}).get("spindle_load", 0),
                    self.state.get("pos", {}).get("x", 0.0),
                    self.state.get("pos", {}).get("y", 0.0),
                    self.state.get("pos", {}).get("z", 0.0)
                ))
                conn.commit()
        except Exception as e:
            print(f"DB Log Error: {e}")

    @property
    def connected(self):
        # Connected if EITHER is connected, or consider checking essential one?
        # For data feed, PLC is essential currently.
        return self.plc_connected or self.nc_connected

    @property
    def is_write_allowed(self):
        """
        Speedio Kernel Safety Firewall.
        Currently strictly locked out. Will be expanded to allow writes ONLY when safe (e.g., machine not running).
        """
        # Master safety switch: locked down per user request.
        return False

    async def write_parameter(self, func, arg, value):
        """
        Safely write a parameter to the machine.
        Example: write_parameter('MCNM', '500     ', '10')
        """
        if not self.is_write_allowed:
            self.log("Safety Firewall Blocked Write Attempt.")
            return {"success": False, "error": "Safety Firewall: Writes are currently locked out."}
            
        # TODO: Implement WRT packet construction and sending using a new session.
        return {"success": False, "error": "Not implemented"}

    def log(self, msg):
        print(msg)
        self.state["debug_log"].append(msg)
        if len(self.state["debug_log"]) > 50:
            self.state["debug_log"].pop(0)

    def compute_checksum(self, payload_str):
        """Calculates Checksum (Protocol Type 2 - Mod 16 variant)"""
        if not payload_str: return "00"
        total = sum(payload_str.encode('ascii'))
        return f"{total % 16:02d}"



    async def send_command_session(self, writer, reader, cmd_type="RED", func="PLCD", arg="BDX 0000"):
        """Send command using an EXISTING session (writer/reader)"""
        if not writer: return None
        
        try:
            arg_padded = f"{arg:<8}"[:8]
            header = f"%C{cmd_type}{func}{arg_padded}  "
            
            payload_for_checksum = header[1:] + "\r"
            # Use the correct checksum method we added
            chk = self.compute_checksum(payload_for_checksum)
            
            payload = f"{header}\r\n{chk}%"
            # print(f"DEBUG TX: {repr(payload)}", flush=True)
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            # Receive Response
            response = b""
            # Safety timeout for read
            try:
                # print("DEBUG: Waiting for response...", flush=True)
                while True: # Changed from 'while b"%" not in response[-1:]' since empty response[-1:] safe but maybe logic is weird
                    chunk = await asyncio.wait_for(reader.read(100), timeout=2.0)
                    if not chunk: break
                    response += chunk
                    if b"%" in response: break # Break as soon as we see terminator
            except asyncio.TimeoutError:
                print("DEBUG: Read Timeout!", flush=True)
                return None
            
            return response.decode('ascii', errors='ignore')
            
        except Exception as e:
            self.log(f"Session Send Error: {e}")
            return None

    def parse_bdx_response(self, resp_str):
        if not resp_str: return None
        try:
            # Clean protocol wrappers
            clean_resp = resp_str.strip()
            if clean_resp.startswith("%"): clean_resp = clean_resp[1:]
            if clean_resp.endswith("%"): clean_resp = clean_resp[:-1]
            
            lines = clean_resp.splitlines()
            
            # Protocol Type 2 Response:
            # Line 0: Header Echo (e.g. RREDPLCDBDX 009800)
            # Line 1: Data (e.g. 11936)
            # Line 2: Checksum (e.g. 14)
            
            # We want Line 1.
            target_lines = []
            if len(lines) >= 2:
                # Normal case: Header + Data (+ Checksum)
                # Use strictly the data line(s). 
                # For PLCD (Single Read), line 1 is data.
                target_lines = [lines[1]] 
            else:
                # Fallback: Parse everything (e.g. if single line response or error)
                target_lines = lines

            vals = []
            for line in target_lines:
                # Tokenize
                line = line.replace(',', ' ')
                tokens = line.split()
                
                for t in tokens:
                    t = t.strip()
                    if not t: continue
                    # Skip common header chars just in case (though line filtering handles most)
                    if "RED" in t or "PLC" in t or "BDX" in t: continue
                    
                    try:
                        vals.append(int(t))
                    except ValueError:
                        try: vals.append(int(t, 16))
                        except: pass
            
            return vals
        except Exception as e:
            self.log(f"Parse Error: {e}")
            return None

    def build_plcr_command(self, signal_type, start_addr, count):
        """Constructs %CREDPLCR command for batch reading"""
        # Header: %CREDPLCR + Signal(8) + Start(4) + 00
        sig_padded = f"{signal_type:<8}"
        addr_padded = f"{start_addr:04d}"
        header = f"%CREDPLCR{sig_padded}{addr_padded}00"
        
        # Payload: \n + Size(4) + \n
        size_str = f"{count:04d}"
        payload = f"\n{size_str}\n"
        
        # Checksum
        chk = self.compute_checksum(payload)
        
        # User Script uses \n before checksum: f"{header}{payload}\n{checksum}%"
        return f"{header}{payload}\n{chk}%"

    def parse_plcr_values(self, resp_str):
        """Parse multi-line PLCR response into list of integers"""
        try:
            # Clean delimiters
            if not resp_str: return []
            parts = resp_str.strip().split('\n')
            
            # Filter out empty strings
            valid_parts = [p.strip() for p in parts if p.strip()]
            
            # Let's look at raw response characteristic:
            # %CREDPLCR...
            # 0020
            # 12345
            # ...
            # XX%
            
            if len(valid_parts) < 3: return []
            
            # Extract logic:
            # Index 0: Header
            # Index 1: Size (e.g. 0160)
            # Index 2..N: Values
            # Index N+1: Checksum
            
            raw_vals = valid_parts[2:-1]
            return [int(x) for x in raw_vals if x.lstrip('-').isdigit()]
            
        except Exception as e:
            print(f"PLCR Parse Error: {e}")
            return []

    def get_latest_state(self):
        return self.state

    async def poll_group(self, config):
        """Poll a specific group of signals using a Single Session"""
        freq_ms = config.get("frequency_ms", 1000)
        # print(f"DEBUG: Poll Group {freq_ms}ms start") 
        signal_keys = config.get("signals", [])
        
        # 1. Determine Target Port for this Group
        # PLCR failed (Empty Data). Reverting to PLCD Loop on Port 10000.
        target_port = self.nc_port
        
        # 2. OPEN SESSION
        writer = None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.ip, target_port), 
                timeout=2.0
            )

            # 3. POLL LOOP (PLCD - Verified Working)
            for key in signal_keys:
                sig_def = self.signals["signals"].get(key)
                if not sig_def: continue

                addr_type = sig_def.get("addr", "BDX")
                base_num = sig_def.get("num", 0)
                data_type = sig_def.get("type", "word")
                
                # Skip X and Y signals to prevent Alarm 7522 (Error 30)
                if addr_type in ["X", "Y"]:
                    continue

                # Format formatting
                arg_str = f"{addr_type} {base_num:04d}"

                # Send using Session
                # Note: send_command_session likely sends "PLCD" by default or we pass it
                resp = await self.send_command_session(writer, reader, func="PLCD", arg=arg_str)
                
                # Parse
                tokens = self.parse_bdx_response(resp)
                
                if tokens:
                    try:
                        # Value extraction
                        val_str = tokens[-1]
                        val = int(float(val_str))
                        
                        # 32-bit Logic Re-implemented
                        if data_type == "long_word":
                            low_word = val
                            # High Word
                            if addr_type in ["X", "Y"]: arg_high = f"{addr_type} {base_num+1:04X}"
                            else: arg_high = f"{addr_type} {base_num+1:04d}"
                            
                            resp_h = await self.send_command_session(writer, reader, func="PLCD", arg=arg_high)
                            tokens_h = self.parse_bdx_response(resp_h)
                            if tokens_h:
                                high_word = int(float(tokens_h[-1]))
                                val = (high_word << 16) | (low_word & 0xFFFF)
                                if val > 0x7FFFFFFF: val -= 0x100000000

                        elif data_type == "bit":
                            bit_idx = sig_def.get("bit_idx", 0)
                            val = (val >> bit_idx) & 1
                            if key == "auto_mode":
                                if val: self.state["machine"]["mode"] = "AUTO"
                                elif self.state.get("machine",{}).get("mode") == "AUTO": 
                                    self.state["machine"]["mode"] = "MANUAL"
                            if key == "cycle_running" and val:
                                self.state["machine"]["mode"] = "RUN"

                        # Scaling
                        scale = sig_def.get("scaling", 1.0)
                        if "position" in key: scale = 0.0001 # Submicron (0.1um)
                        elif "feed_rate" in key: scale = 0.001
                        elif "load" in key: scale = 0.1
                        elif "spindle_rpm" in key: 
                            scale = 1.0
                            val = max(0, val) # Clamp negative RPM (e.g. -1 when stopped)

                        final_val = val * scale
                        self.state[key] = final_val
                        
                        # Nested Compat
                        if "position" in key:
                            axis = key.split("_")[-1]
                            if "pos" not in self.state: self.state["pos"] = {}
                            self.state["pos"][axis] = final_val
                        elif key in ["spindle_rpm", "spindle_load", "feed_rate"]:
                             if "load" not in self.state: self.state["load"] = {}
                             self.state["load"][key] = final_val
                        elif key == "tool_number":
                             if "tools" not in self.state: self.state["tools"] = {}
                             self.state["tools"]["current"] = int(final_val)
                        elif key == "program_number":
                             if "machine" not in self.state: self.state["machine"] = {}
                             self.state["machine"]["program"] = str(int(final_val))

                    except ValueError: pass

            self.state["status"] = "Connected"
            self.nc_connected = True
            # print(f"DEBUG FULL STATE: {self.state}", flush=True)

        except Exception as e:
            self.log(f"Session Error ({target_port}): {repr(e)}")
            self.state["status"] = "Disconnected"
            self.nc_connected = False
        finally:
            if writer:
                try:
                    writer.close()
                    await writer.wait_closed()
                except: pass

    async def disconnect(self):
        # Stub for main.py compatibility
        self.running = False
        pass

    async def data_polling_loop(self):
        try:
            print("DEBUG: data_polling_loop started", flush=True)
            last_polled_group = {} 
            last_db_log = time.time()
            
            # Initial wait
            print("DEBUG: Before sleep(0.5)", flush=True)
            await asyncio.sleep(0.5)
            print("DEBUG: After sleep(0.5)", flush=True)
            
            # print(f"DEBUG: Entering while loop. Running: {self.running}", flush=True)
            while self.running:
                # print(f"DEBUG: Loop tick. Configs: {len(self.signals.get('polling_configs', []))}", flush=True)
                try:
                    # Removed 'if not self.connected' check because connections are now on-demand
                    
                    now = time.time()
                    if now - last_db_log >= 10.0:
                        if self.nc_connected:
                            self.log_state_to_db()
                        last_db_log = now
                    polling_configs = self.signals.get("polling_configs", [])
                    
                    for config in polling_configs:
                        freq_ms = config.get("frequency_ms", 1000)
                        config_id = str(freq_ms) + str(config.get("signals", []))
                        last_ts = last_polled_group.get(config_id, 0)
                        
                        if (now - last_ts) * 1000 >= freq_ms:
                            # Time to poll this group
                            last_polled_group[config_id] = now
                            await self.poll_group(config)
                            
                except Exception as e:
                    print(f"Main Loop Error: {e}")
                    await asyncio.sleep(1)
                    await asyncio.sleep(1)
            
            await asyncio.sleep(0.1) # Main loop ticker
        except Exception:
            print("CRITICAL ERROR IN POLLING LOOP:", flush=True)
            traceback.print_exc()
