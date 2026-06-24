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
                    if not param_id: continue
                    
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

    def compute_checksum(self, payload_str):
        if not payload_str: return "00"
        total = sum(payload_str.encode('ascii'))
        return f"{total % 16:02d}"

    async def send_command_session(self, writer, reader, cmd_type="RED", func="PLCD", arg="BDX 0000"):
        if not writer: return None
        try:
            arg_padded = f"{arg:<8}"[:8]
            header = f"%C{cmd_type}{func}{arg_padded}  "
            payload_for_checksum = header[1:] + "\r"
            chk = self.compute_checksum(payload_for_checksum)
            payload = f"{header}\r\n{chk}%"
            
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
                return None
            
            return response.decode('ascii', errors='ignore')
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
        # Synthesize machine_mode_text from available flags
        if self.state.get("auto_mode") == 1:
            self.state["machine_mode_text"] = "MEM (AUTO)"
        elif self.state.get("nc_ready") == 1:
            self.state["machine_mode_text"] = "MDI / JOG"
        else:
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
                                base_num = int(address_or_param)
                                arg_high = f"{addr_type} {base_num+1:04d}"
                                
                                resp_h = await self.send_command_session(writer, reader, func="PLCD", arg=arg_high)
                                tokens_h = self.parse_bdx_response(resp_h)
                                if tokens_h:
                                    high_word = int(float(tokens_h[-1]))
                                    val = (high_word << 16) | (low_word & 0xFFFF)
                                    if val > 0x7FFFFFFF: val -= 0x100000000

                            elif data_type == "bit":
                                bit_idx = sig_def.get("bit_idx")
                                if bit_idx and bit_idx.strip():
                                    b_idx = int(bit_idx)
                                    val = (val >> b_idx) & 1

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

    async def poll_files_loop(self):
        atctl_counter = 0
        tols_counter = 0
        while self.running:
            try:
                if self.nc_connected:
                    # Poll MONTR
                    montr_resp = await self.poll_file("MONTR")
                    if montr_resp:
                        montr_data = self.parse_montr(montr_resp)
                        if montr_data:
                            self.state.update(montr_data)
                    
                    # Poll ALARM
                    alarm_resp = await self.poll_file("ALARM")
                    if alarm_resp:
                        alarm_data = self.parse_alarm(alarm_resp)
                        if alarm_data:
                            self.state["active_alarms"] = ", ".join(alarm_data["alarms"]) if alarm_data["alarms"] else "None"
                            self.state["active_warnings"] = ", ".join(alarm_data["warnings"]) if alarm_data["warnings"] else "None"

                    # Poll ATCTL (ATC tool table) every 10 seconds
                    atctl_counter += 1
                    if atctl_counter >= 2:
                        atctl_counter = 0
                        atctl_resp = await self.poll_file("ATCTL")
                        if atctl_resp:
                            pockets = self.parse_atctl(atctl_resp)
                            if pockets:
                                self.state["pocket_state"] = pockets
                                
                    # Poll TOLS (Offsets and Life) every 30 seconds
                    tols_counter += 1
                    if tols_counter >= 6:
                        tols_counter = 0
                        tols_resp = await self.poll_file("TOLSM1")
                        if not tols_resp:
                            tols_resp = await self.poll_file("TOLSI1")
                        if tols_resp:
                            tols_data = self.parse_tols(tols_resp)
                            if tols_data:
                                self.state["cnc_tools"] = tols_data["tools"]
                                self.state["cnc_groups"] = tols_data["groups"]
                                self._sync_tools_to_db(tols_data)
            except Exception as e:
                print(f"File Poll Loop Error: {e}")
            await asyncio.sleep(5.0)

    async def data_polling_loop(self):
        try:
            print("DEBUG: data_polling_loop started", flush=True)
            
            # Start the slow file polling loop task
            file_task = asyncio.create_task(self.poll_files_loop())
            
            async def run_group(interval_s, param_ids):
                while self.running:
                    start = time.time()
                    await self.poll_group_with_lock(interval_s, param_ids)
                    elapsed = time.time() - start
                    sleep_time = max(0.01, interval_s - elapsed)
                    await asyncio.sleep(sleep_time)

            tasks = []
            for interval, params in self.polling_groups.items():
                tasks.append(asyncio.create_task(run_group(interval, params)))
                
            while self.running:
                await asyncio.sleep(1)
                
            for task in tasks:
                task.cancel()
            file_task.cancel()
                
        except Exception:
            print("CRITICAL ERROR IN POLLING LOOP:", flush=True)
            traceback.print_exc()
