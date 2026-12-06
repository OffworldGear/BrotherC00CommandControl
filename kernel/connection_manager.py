import asyncio
import socket
import os
import time
import traceback
import sqlite3
import datetime
import csv
import re

# Brother C00 Type 2 Protocol Implementation (Dual Port)
# NC Port: 10000 (Programs, Tools, Alarms)
# PLC Port: 20000 (Realtime IO, BDX, X, Y)

class SpeedioConnection:
    def __init__(self, ip="192.168.86.202", nc_port=10000, plc_port=20000):
        self.ip = ip
        self.nc_port = nc_port
        self.plc_port = plc_port
        
        # Load alarm definitions
        self.alarm_defs = {}
        try:
            import json
            with open(os.path.join(os.path.dirname(__file__), "alarm_definitions.json"), "r", encoding="utf-8") as f:
                self.alarm_defs = json.load(f)
        except Exception as e:
            print(f"Failed to load alarm definitions: {e}")
        
        self.nc_connected = False
        self.plc_connected = False
        self.running = True
        
        # Socket Serialization Lock to protect CNC hardware
        self.nc_lock = asyncio.Lock()
        
        self.last_error = None
        
        # Load CSV Logging Config
        self.signals = {}
        self.polling_groups = {}  # { interval_s: [param_id, param_id] }
        self._load_csv_config()
        
        # State is a flat dictionary now
        self.state = {
            "status": "Disconnected",
            "debug_log": [],
            "power_on_time": "----",
            "operation_time": "----",
            "active_alarms": "None",
            "active_warnings": "None"
        }
        
        # Used for event-driven logging
        self.last_logged_values = {}
        
        self.db_path = os.path.join(os.path.dirname(__file__), "speedio_log.db")
        self._init_db()

    def _load_csv_config(self):
        try:
            config_path = os.path.join(os.path.dirname(__file__), "logging_config.csv")
            with open(config_path, "r", newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    param_id = row["parameter_id"].strip()
                    if not param_id or param_id.startswith('#'): continue
                    
                    try:
                        interval = float(row.get("poll_interval_s", 0))
                    except ValueError:
                        interval = 0.0
                        
                    self.signals[param_id] = row
                    
                    if interval > 0:
                        if interval not in self.polling_groups:
                            self.polling_groups[interval] = []
                        self.polling_groups[interval].append(param_id)
                        
            print(f"Loaded {len(self.signals)} parameters. Active polling groups: {list(self.polling_groups.keys())}")
        except Exception as e:
            print(f"Failed to load CSV config: {e}")

    def _init_db(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS parameter_log (
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        parameter_id TEXT,
                        value REAL,
                        value_text TEXT
                    )
                ''')
                
                # Keep legacy table for backwards compat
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

    def log_event(self, param_id, value, value_text=""):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO parameter_log (parameter_id, value, value_text)
                    VALUES (?, ?, ?)
                ''', (param_id, value, value_text))
                conn.commit()
        except Exception as e:
            print(f"DB Log Error: {e}")

    def evaluate_logging(self, param_id, new_value):
        sig_def = self.signals.get(param_id, {})
        policy = sig_def.get("log_policy", "on_change")
        if policy == "never": return
        
        if policy == "always":
            self.log_event(param_id, new_value)
            self.last_logged_values[param_id] = new_value
            return
            
        if policy == "on_change":
            try:
                thresh = float(sig_def.get("change_threshold", 0))
            except ValueError:
                thresh = 0.0
                
            last_val = self.last_logged_values.get(param_id, None)
            
            if last_val is None or abs(new_value - last_val) >= thresh:
                self.log_event(param_id, new_value)
                self.last_logged_values[param_id] = new_value

    def pause_polling(self):
        self.paused = True

    def resume_polling(self):
        self.paused = False

    @property
    def connected(self):
        return self.nc_connected

    @property
    def is_write_allowed(self):
        """
        Speedio Kernel Safety Firewall.
        Currently strictly locked out.
        """
        return False

    def log(self, msg):
        print(msg)
        self.state["debug_log"].append(msg)
        if len(self.state["debug_log"]) > 50:
            self.state["debug_log"].pop(0)

    def compute_checksum(self, data_str: str) -> str:
        total = sum(ord(c) for c in data_str)
        return f"{total % 16:02d}"

    async def send_command_session(self, writer, reader, cmd_type="RED", func="PLCD", arg="BDX 0000"):
        if not writer: return None
        try:
            if cmd_type == "RED":
                if len(arg) > 10:
                    arg_padded = arg
                else:
                    arg_padded = f"{arg:<10}"
                header = f"%C{cmd_type}{func}{arg_padded}"
            elif cmd_type == "LOD":
                if len(arg) > 8:
                    arg_padded = arg
                else:
                    arg_padded = f"{arg:<8}"
                header = f"%C{cmd_type}{arg_padded}"
            else:
                if len(arg) > 8:
                    arg_padded = arg
                else:
                    arg_padded = f"{arg:<8}"
                header = f"%C{cmd_type}{func}{arg_padded}  "
            
            payload_for_checksum = header[1:] + "\r"
            chk = self.compute_checksum(payload_for_checksum)
            payload = f"{header}\r\n{chk}%"
            print(f"DEBUG: sending payload -> {repr(payload)}", flush=True)
            
            writer.write(payload.encode('ascii'))
            await writer.drain()
            
            response = b""
            try:
                while True:
                    chunk = await asyncio.wait_for(reader.read(100), timeout=2.0)
                    if not chunk: break
                    response += chunk
                    if b"%" in response: break
            except asyncio.TimeoutError:
                print("DEBUG: recv timeout", flush=True)
                return None
            
            print(f"DEBUG: recv response -> {repr(response)}", flush=True)
            decoded_resp = response.decode('ascii', errors='ignore')
            print(f"DEBUG: received -> {repr(decoded_resp)}", flush=True)
            
            # C00 controller needs a brief moment to clear its receive buffer
            # before the next command arrives, or it throws CM7522 syntax error.
            await asyncio.sleep(0.05)
            
            return decoded_resp
        except Exception as e:
            self.log(f"Session Send Error: {e}")
            return None

    def parse_bdx_response(self, resp_str):
        if not resp_str: return None
        try:
            clean_resp = resp_str.strip()
            if clean_resp.startswith("%"): clean_resp = clean_resp[1:]
            if clean_resp.endswith("%"): clean_resp = clean_resp[:-1]
            
            lines = clean_resp.splitlines()
            if "BX" in lines[0] and not "BDX" in lines[0]:
                # BX response puts value at the end of the first line, e.g. RREDPLCDBX 0153 30
                # The last character is '0' or '1'
                val_str = lines[0].strip()[-1:]
                try: return [int(val_str)]
                except: return None
                
            target_lines = [lines[1]] if len(lines) >= 2 else lines

            vals = []
            for line in target_lines:
                line = line.replace(',', ' ')
                tokens = line.split()
                for t in tokens:
                    t = t.strip()
                    if not t: continue
                    if "RED" in t or "PLC" in t or "BDX" in t or "BX" in t: continue
                    try: vals.append(int(t))
                    except ValueError:
                        try: vals.append(int(t, 16))
                        except: pass
            return vals
        except Exception as e:
            self.log(f"Parse Error: {e}")
            return None

    def get_latest_state(self):
        # Synthesize machine_mode_text from available flags if HTML scraping hasn't found something better
        mode_from_html = self.state.get("machine_mode_text") not in [None, "UNKNOWN", "MEM (AUTO)", "MDI / JOG"]
        if self.state.get("machine_alarm"):
            active = self.state.get("active_alarms")
            if active and isinstance(active, list) and len(active) > 0:
                first_alarm = active[0]
                self.state["machine_mode_text"] = f"ALARM: {first_alarm['code']} - {first_alarm['message'].split(',')[0]}"
            else:
                self.state["machine_mode_text"] = "ALARM"
        elif self.state.get("auto_mode") == 1:
            self.state["machine_mode_text"] = "MEM (AUTO)"
        elif self.state.get("nc_ready") == 1:
            self.state["machine_mode_text"] = "MDI / JOG"
        elif not mode_from_html:
            self.state["machine_mode_text"] = "UNKNOWN"
            
        return self.state

    async def poll_file(self, filename):
        """Poll a file from the NC using TCP Protocol Type 2"""
        async with self.nc_lock:
            writer = None
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.ip, self.nc_port), 
                    timeout=2.0
                )
                
                # Split filename into 4-char func and remaining msg
                func = filename[:4]
                msg = filename[4:]
                
                resp = await self.send_command_session(writer, reader, cmd_type="RED", func=func, arg=msg)
                return resp
            except Exception as e:
                return None
            finally:
                if writer:
                    try:
                        writer.close()
                        await writer.wait_closed()
                    except: pass

    def parse_montr(self, resp_str):
        if not resp_str: return None
        try:
            lines = resp_str.strip().splitlines()
            for line in lines:
                line = line.strip()
                if line.startswith("T01"):
                    parts = line.split(",")
                    if len(parts) >= 4:
                        def parse_hhhhmmsss(s):
                            s = s.strip().replace("'", "")
                            if len(s) < 9:
                                s = s.zfill(9)
                            try:
                                hours = int(s[:4])
                                minutes = int(s[4:6])
                                seconds = float(s[6:]) / 10.0
                                return f"{hours}h {minutes}m {seconds:.1f}s"
                            except:
                                return "----"
                            
                        return {
                            "total_operation_time": parse_hhhhmmsss(parts[1]),
                            "power_on_time": parse_hhhhmmsss(parts[2]),
                            "operation_time": parse_hhhhmmsss(parts[3])
                        }
            return None
        except Exception as e:
            self.log(f"Parse MONTR Error: {e}")
            return None

    def parse_alarm(self, resp_str):
        if not resp_str: return None
        try:
            lines = resp_str.strip().splitlines()
            alarms = []
            warnings = []
            
            categories = {
                "01": "EX", "02": "EC", "03": "SV", "04": "NC",
                "05": "IO", "06": "SP", "07": "SM", "08": "SL",
                "09": "CM", "10": "ES", "11": "FC", "90": "OM"
            }
            
            for line in lines:
                line = line.strip()
                if line.startswith("E") and "," in line:
                    parts = line.split(",")
                    for part in parts[1:]:
                        part = part.strip().replace("'", "").replace("%", "")
                        if not part.isdigit() or len(part) < 6: continue
                        if len(part) < 10:
                            part = part.zfill(10)
                        cat_code = part[:2]
                        alarm_no = part[2:6]
                        aux_no = part[6:]
                        
                        category = categories.get(cat_code, "ALM")
                        if cat_code == "90": # Operator Message / Warning
                            warnings.append(f"{category}{alarm_no}")
                        else:
                            alarms.append(f"{category}{alarm_no}")
            return {"alarms": alarms, "warnings": warnings}
        except Exception as e:
            self.log(f"Parse ALARM Error: {e}")
            return None

    async def poll_group_with_lock(self, interval_s, param_ids):
        """Poll a group, using the lock to serialize CNC access"""
        async with self.nc_lock:
            writer = None
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.ip, self.nc_port), 
                    timeout=2.0
                )

                for param_id in param_ids:
                    sig_def = self.signals.get(param_id)
                    if not sig_def: continue

                    addr_type = sig_def.get("cnc_command_type", "BDX")
                    address_or_param = sig_def.get("address_or_param", "0000")
                    data_type = sig_def.get("data_type", "int16")

                    arg_str = f"{addr_type} {address_or_param}"
                    resp = await self.send_command_session(writer, reader, func="PLCD", arg=arg_str)
                    tokens = self.parse_bdx_response(resp)

                    if tokens:
                        try:
                            val_str = tokens[-1]
                            val = int(float(val_str))
                            
                            # 32-bit Logic
                            if data_type == "int32":
                                low_word = val
                                base_num = int(address_or_param, 16)
                                arg_high = f"{addr_type} {base_num+1:04X}"
                                
                                resp_h = await self.send_command_session(writer, reader, func="PLCD", arg=arg_high)
                                tokens_h = self.parse_bdx_response(resp_h)
                                if tokens_h:
                                    high_word = int(float(tokens_h[-1]))
                                    val = (high_word << 16) | (low_word & 0xFFFF)
                                    if val > 0x7FFFFFFF: val -= 0x100000000
                            
                            # Bit Logic
                            elif data_type == "bit":
                                bit_idx_str = sig_def.get("bit_idx")
                                if bit_idx_str:
                                    bit_idx = int(float(str(bit_idx_str)))
                                    val = (val >> bit_idx) & 1

                            # Scaling
                            try:
                                scale = float(sig_def.get("scaling", 1.0))
                            except ValueError:
                                scale = 1.0
                                
                            final_val = val * scale
                            
                            # Special mappings for generic names
                            if param_id == "machine_mode":
                                mode_text = "UNKNOWN"
                                if final_val == 0: mode_text = "MDI"
                                elif final_val == 1: mode_text = "MEM"
                                elif final_val == 2: mode_text = "JOG"
                                self.state["machine_mode_text"] = mode_text

                            self.state[param_id] = final_val
                            
                            # Event-driven logging
                            self.evaluate_logging(param_id, final_val)

                        except ValueError: pass

                self.state["status"] = "Connected"
                self.nc_connected = True

            except Exception as e:
                self.state["status"] = "Disconnected"
                self.nc_connected = False
            finally:
                if writer:
                    try:
                        writer.close()
                        await writer.wait_closed()
                    except: pass

    async def disconnect(self):
        self.running = False
        pass

    def parse_atctl(self, resp_str):
        if not resp_str: return None
        try:
            lines = resp_str.strip().splitlines()
            pockets = {}
            for line in lines:
                line = line.strip()
                if line.startswith("M") and "," in line:
                    parts = line.split(",")
                    label = parts[0].strip()
                    if label.startswith("M"):
                        try:
                            num = int(label[1:])
                            tool_str = parts[1].strip().replace("'", "")
                            tool_no = int(tool_str)
                            # num = 1 is Spindle
                            # num = 2 is Pocket 1, etc.
                            if 2 <= num <= 22:
                                pocket_idx = num - 1
                                pockets[pocket_idx] = None if (tool_no == 0 or tool_no == 255) else tool_no
                            elif num == 1:
                                pockets["spindle"] = None if (tool_no == 0 or tool_no == 255) else tool_no
                        except ValueError:
                            pass
            return pockets
        except Exception as e:
            self.log(f"Parse ATCTL Error: {e}")
            return None

    def parse_tols(self, resp_str):
        if not resp_str: return None
        try:
            lines = resp_str.strip().splitlines()
            tools_data = {}
            groups = {}
            for line in lines:
                line = line.strip()
                if line.startswith("T") and "," in line:
                    parts = line.split(",")
                    if len(parts) >= 9:
                        t_label = parts[0].strip()
                        try:
                            t_num = int(t_label[1:])
                            length_offset = float(parts[1].strip())
                            length_wear = float(parts[2].strip())
                            cutter_comp = float(parts[3].strip())
                            cutter_wear = float(parts[4].strip())
                            life_unit = int(parts[5].strip())
                            max_life = float(parts[6].strip())
                            life_warning = float(parts[7].strip())
                            current_life = float(parts[8].strip())
                            
                            tool_name = ""
                            if len(parts) >= 10:
                                tool_name = parts[9].strip().replace("'", "")
                                
                            tools_data[t_num] = {
                                "tool_number": t_num,
                                "length_offset": length_offset,
                                "wear_offset": length_wear,
                                "life_unit": life_unit,
                                "max_life": max_life,
                                "current_life": current_life,
                                "name": tool_name
                            }
                        except ValueError:
                            pass
                elif line.startswith("Y") and "," in line:
                    parts = line.split(",")
                    y_label = parts[0].strip()
                    try:
                        g_num = int(y_label[1:])
                        tools_str = "".join(parts[1:]).strip().replace("'", "")
                        tool_list = []
                        for idx in range(0, len(tools_str), 2):
                            t_str = tools_str[idx:idx+2]
                            if t_str.isdigit():
                                t_val = int(t_str)
                                if t_val > 0:
                                    tool_list.append(t_val)
                        if tool_list:
                            groups[g_num] = tool_list
                    except ValueError:
                        pass
            return {"tools": tools_data, "groups": groups}
        except Exception as e:
            self.log(f"Parse TOLS Error: {e}")
            return None

    def _sync_tools_to_db(self, tols_data):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                for t_num, t_info in tols_data["tools"].items():
                    cursor.execute("SELECT tool_number FROM master_library WHERE tool_number = ?", (t_num,))
                    exists = cursor.fetchone()
                    if exists:
                        if t_info["life_unit"] == 2:
                            cursor.execute('''
                                UPDATE master_library
                                SET length_offset = ?, wear_offset = ?, current_life_minutes = ?
                                WHERE tool_number = ?
                            ''', (t_info["length_offset"], t_info["wear_offset"], t_info["current_life"], t_num))
                        else:
                            cursor.execute('''
                                UPDATE master_library
                                SET length_offset = ?, wear_offset = ?
                                WHERE tool_number = ?
                            ''', (t_info["length_offset"], t_info["wear_offset"], t_num))
                for g_num, t_list in tols_data["groups"].items():
                    cursor.execute("DELETE FROM tool_groups WHERE group_number = ?", (g_num,))
                    for t_val in t_list:
                        cursor.execute("SELECT tool_number FROM master_library WHERE tool_number = ?", (t_val,))
                        if cursor.fetchone():
                            cursor.execute("INSERT OR IGNORE INTO tool_groups (group_number, tool_number) VALUES (?, ?)", (g_num, t_val))
                conn.commit()
        except Exception as e:
            print(f"Sync tools to DB error: {e}")

    def _sync_pockets_to_db(self, pockets):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Clear all pots first
                cursor.execute("UPDATE master_library SET magazine_pot = NULL")
                for idx, tool_no in pockets.items():
                    if idx == "spindle": continue
                    if tool_no:
                        cursor.execute("UPDATE master_library SET magazine_pot = ? WHERE tool_number = ?", (idx + 1, tool_no))
                conn.commit()
        except Exception as e:
            print(f"Sync pockets to DB error: {e}")

    async def sync_tools_native(self):
        try:
            async with self.nc_lock:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.ip, self.nc_port), 
                    timeout=5.0
                )
                
                # 1. Sync Tool Library Data (Offsets, Wear, Life)
                tols_resp = await self.send_command_session(writer, reader, cmd_type="LOD", func="    ", arg="TOLS    ")
                if tols_resp:
                    tols_data = self.parse_tols(tols_resp)
                    if tols_data:
                        self._sync_tools_to_db(tols_data)
                        
                # 2. Sync Tool Magazine Pockets
                atctl_resp = await self.send_command_session(writer, reader, cmd_type="LOD", func="    ", arg="ATCTL   ")
                if atctl_resp:
                    pockets_data = self.parse_atctl(atctl_resp)
                    if pockets_data:
                        self._sync_pockets_to_db(pockets_data)
                        
                print("Successfully synced tool library natively via Protocol Type 2.")
                return True
            return False
        except Exception as e:
            self.log(f"Native Tool Sync Error: {e}")
            return False

    async def poll_files_loop(self):
        pass

    def trigger_tool_sync(self):
        pass # Replaced by FTP manager on-demand sync

    async def tool_polling_loop(self):
        import urllib.request
        import urllib.error
        import re
        
        if "tools" not in self.state: self.state["tools"] = {}
        if "magazine" not in self.state: self.state["magazine"] = {"spindle": None, "pockets": {}}
        
        while self.running:
            if getattr(self, "paused", False):
                await asyncio.sleep(1.0)
                continue

            try:
                loop = asyncio.get_event_loop()
                def fetch_pages():
                    import urllib.request
                    import urllib.error
                    html_tool = None
                    html_log = None
                    try:
                        html_tool = urllib.request.urlopen('http://192.168.86.202/tool', timeout=2.0).read().decode('utf-8', errors='ignore')
                    except urllib.error.URLError:
                        pass
                    try:
                        html_log = urllib.request.urlopen('http://192.168.86.202/running_log', timeout=2.0).read().decode('utf-8', errors='ignore')
                    except urllib.error.URLError:
                        pass
                    return html_tool, html_log
                        
                html, html_log = await loop.run_in_executor(None, fetch_pages)
                
                if html:
                    lines = html.splitlines()
                    next_tool_found = False
                    for i, line in enumerate(lines):
                        if 'pod_same' in line or 'pod_now_on_big' in line:
                            pot_match = re.search(r'>&nbsp;(\d+)<', line)
                            if pot_match:
                                if i + 1 < len(lines):
                                    tool_line = lines[i+1]
                                    tool_match = re.search(r'>(\d+)<', tool_line)
                                    if tool_match:
                                        t_num = int(tool_match.group(1))
                                        self.state["magazine"]["spindle"] = t_num if t_num != 0 else None
                                        self.state["tool_current"] = t_num if t_num != 0 else None
                        
                        if 'pod_next_same' in line or 'pod_next_on_big' in line:
                            pot_match = re.search(r'>&nbsp;(\d+)<', line)
                            if pot_match and i + 1 < len(lines):
                                tool_match = re.search(r'>(\d+)<', lines[i+1])
                                if tool_match:
                                    t_num = int(tool_match.group(1))
                                    self.state["tool_next"] = t_num if t_num != 0 else None
                                    next_tool_found = True
                    
                    if not next_tool_found:
                        self.state["tool_next"] = None

                if html_log:
                    lines = html_log.splitlines()
                    for i, line in enumerate(lines):
                        if 'Operation time</td>' in line:
                            if i + 1 < len(lines):
                                val_match = re.search(r'>([\d: ]+)<', lines[i+1])
                                if val_match:
                                    val = val_match.group(1).strip()
                                    parts = val.split(':')
                                    if len(parts) == 3:
                                        self.state["operation_time"] = f"{int(parts[0])}h {int(parts[1])}m {int(parts[2])}s"
                                    else:
                                        self.state["operation_time"] = val
                        elif 'Power on time</td>' in line:
                            if i + 1 < len(lines):
                                val_match = re.search(r'>([\d: ]+)<', lines[i+1])
                                if val_match:
                                    val = val_match.group(1).strip()
                                    parts = val.split(':')
                                    if len(parts) == 3:
                                        self.state["power_on_time"] = f"{int(parts[0])}h {int(parts[1])}m {int(parts[2])}s"
                                    else:
                                        self.state["power_on_time"] = val
                        elif 'Status :' in line:
                            status_match = re.search(r'Status\s*:\s*([A-Za-z]+)', line)
                            if status_match:
                                self.state["machine_mode_text"] = status_match.group(1).upper()
            except Exception as e:
                self.log(f"Tool HTTP Polling Error: {e}")
                
            await asyncio.sleep(2.0)

    async def http_polling_loop(self):
        import urllib.request
        import re
        while self.running:
            if getattr(self, "paused", False):
                await asyncio.sleep(1.0)
                continue

            try:
                # Poll alarm log
                html_alarms = await asyncio.to_thread(
                    lambda: urllib.request.urlopen(f"http://{self.ip}/alarm_log", timeout=2).read().decode('utf-8')
                )
                
                # Extract active alarms (those not greyed out/deleted or present in alarm_level rows)
                alarms = []
                matches = re.finditer(r'<tr[^>]*class=\"[^\"]*alarm_level_[1-4][^\"]*\"[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>', html_alarms, re.IGNORECASE | re.DOTALL)
                for m in matches:
                    code = m.group(1).strip()
                    msg = m.group(2).strip()
                    
                    digits = re.search(r'\d{4}', code)
                    digits = digits.group(0) if digits else code
                    
                    alarm_info = self.alarm_defs.get(code) or self.alarm_defs.get(digits) or {"stop_level": 5, "cancel_level": 3}
                    
                    alarms.append({
                        "code": code,
                        "message": msg,
                        "stop_level": alarm_info["stop_level"],
                        "cancel_level": alarm_info["cancel_level"]
                    })
                
                if alarms:
                    self.state["machine_alarm"] = True
                    self.state["active_alarms"] = alarms
                else:
                    self.state["machine_alarm"] = False
                    self.state["active_alarms"] = []
                
                # Poll running log for Mode
                html_log = await asyncio.to_thread(
                    lambda: urllib.request.urlopen(f"http://{self.ip}/running_log", timeout=2).read().decode('utf-8')
                )
                m = re.search(r'Status\s*:\s*(.*?)</td>', html_log)
                if m:
                    status_text = m.group(1).strip()
                    self.state["machine_mode_text"] = status_text
                    self.state["machine_auto"] = ("auto" in status_text.lower() or "mem" in status_text.lower() or "running" in status_text.lower())
                
                await asyncio.sleep(2.0)
            except Exception as e:
                self.log(f"HTTP Poll Error: {e}")
                await asyncio.sleep(5.0)

    async def data_polling_loop(self):
        try:
            print("DEBUG: data_polling_loop started", flush=True)
            
            # Start the slow file polling loop task
            file_task = asyncio.create_task(self.tool_polling_loop())
            
            async def run_group(interval_s, param_ids):
                while self.running:
                    if getattr(self, "paused", False):
                        await asyncio.sleep(1.0)
                        continue

                    start = time.time()
                    await self.poll_group_with_lock(interval_s, param_ids)
                    elapsed = time.time() - start
                    sleep_time = max(0.01, interval_s - elapsed)
                    await asyncio.sleep(sleep_time)

            tasks = []
            for interval, params in self.polling_groups.items():
                tasks.append(asyncio.create_task(run_group(interval, params)))
                
            while self.running:
                if getattr(self, "paused", False):
                    await asyncio.sleep(1.0)
                    continue

                await asyncio.sleep(1)
                
            for task in tasks:
                task.cancel()
            file_task.cancel()
                
        except Exception:
            print("CRITICAL ERROR IN POLLING LOOP:", flush=True)
            traceback.print_exc()
