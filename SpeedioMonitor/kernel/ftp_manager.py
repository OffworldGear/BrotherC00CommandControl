from ftplib import FTP
import io
import asyncio
import sqlite3

class FTPManager:
    def __init__(self, ip, username="OWG", password="OWG", db_path="speedio_log.db"):
        self.ip = ip
        self.username = username
        self.password = password
        self.db_path = db_path

    async def sync_tools(self):
        return await asyncio.to_thread(self._sync_tools_blocking)
        
    def _sync_tools_blocking(self):
        try:
            with FTP(self.ip, timeout=5) as ftp:
                ftp.login(self.username, self.password)
                
                # ATCTL.NC holds pot -> tool mapping
                bio_atctl = io.BytesIO()
                ftp.retrbinary('RETR ATCTL.NC', bio_atctl.write)
                atctl_content = bio_atctl.getvalue().decode('utf-8')
                
                # TOLSM1.NC holds tool details
                bio_tols = io.BytesIO()
                ftp.retrbinary('RETR TOLSM1.NC', bio_tols.write)
                tols_content = bio_tols.getvalue().decode('utf-8')
                
                try:
                    ftp.quit()
                except:
                    pass
            
            pockets = {}
            for line in atctl_content.splitlines():
                line = line.strip()
                if not line: continue
                parts = [x.strip() for x in line.split(',')]
                if len(parts) >= 2:
                    m_code = parts[0]
                    tool_id = int(parts[1]) if parts[1].isdigit() else None
                    if m_code.startswith('M') and m_code[1:].isdigit():
                        m_num = int(m_code[1:])
                        if 2 <= m_num <= 22: # M02 to M22 is Pot 1 to Pot 21
                            pot_num = m_num - 1
                            pockets[pot_num] = tool_id if tool_id != 0 else None
            
            tools_data = {}
            for line in tols_content.splitlines():
                line = line.strip()
                if not line: continue
                if line.startswith("T") and "," in line:
                    parts = line.split(",")
                    t_label = parts[0].strip()
                    try:
                        t_num = int(t_label[1:])
                        length_offset = float(parts[1].strip()) if len(parts) > 1 and parts[1].strip() else 0.0
                        length_wear = float(parts[2].strip()) if len(parts) > 2 and parts[2].strip() else 0.0
                        diameter = float(parts[3].strip()) if len(parts) > 3 and parts[3].strip() else 0.0
                        diameter_wear = float(parts[4].strip()) if len(parts) > 4 and parts[4].strip() else 0.0
                        
                        # Use diameter_wear if length_wear is 0, as some setups use one or the other
                        wear_offset = length_wear if length_wear != 0.0 else diameter_wear
                        
                        life_unit = parts[5].strip() if len(parts) > 5 else "0"
                        max_life = float(parts[6].strip()) if len(parts) > 6 and parts[6].strip() else 0.0
                        current_life = float(parts[8].strip()) if len(parts) > 8 and parts[8].strip() else 0.0
                        
                        tool_name = parts[9].strip().replace("'", "") if len(parts) > 9 else ""

                        tools_data[t_num] = {
                            "tool_number": t_num,
                            "length_offset": length_offset,
                            "diameter": diameter,
                            "wear_offset": wear_offset,
                            "max_life": max_life,
                            "current_life": current_life,
                            "name": tool_name
                        }
                    except ValueError:
                        pass
                        
            # Sync to DB
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Clear all pots first
                cursor.execute("UPDATE magazine_state SET tool_number = NULL")
                for pot_num, tool_no in pockets.items():
                    if tool_no:
                        cursor.execute("UPDATE magazine_state SET tool_number = ? WHERE pocket_number = ?", (tool_no, pot_num))
                        
                for t_num, t_data in tools_data.items():
                    cursor.execute("""
                        INSERT INTO master_library (
                            tool_number, name, diameter, length_offset, wear_offset, max_life_minutes, current_life_minutes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(tool_number) DO UPDATE SET
                            name = excluded.name,
                            diameter = excluded.diameter,
                            length_offset = excluded.length_offset,
                            wear_offset = excluded.wear_offset,
                            max_life_minutes = excluded.max_life_minutes,
                            current_life_minutes = excluded.current_life_minutes
                    """, (
                        t_data["tool_number"], t_data["name"], t_data["diameter"],
                        t_data["length_offset"], t_data["wear_offset"],
                        t_data["max_life"], t_data["current_life"]
                    ))
                conn.commit()
            return True
        except Exception as e:
            print(f"FTP Sync Error: {e}")
            return False

    async def list_remote_files(self):
        return await asyncio.to_thread(self._list_remote_files_blocking)
        
    def _list_remote_files_blocking(self):
        try:
            with FTP(self.ip, timeout=5) as ftp:
                ftp.login(self.username, self.password)
                files = []
                
                lines = []
                try:
                    ftp.retrlines("LIST", lines.append)
                except Exception as e:
                    print(f"FTP MLSD/LIST Error: {e}")
                    
                try:
                    ftp.quit()
                except:
                    pass
            
            for line in lines:
                parts = line.split()
                if len(parts) >= 9:
                    name = " ".join(parts[8:])
                    size = parts[4]
                    is_dir = line.startswith("d")
                    files.append({"name": name, "size": size, "is_dir": is_dir, "raw": line})
                else:
                    files.append({"name": line, "size": 0, "is_dir": False, "raw": line})
            return files
        except Exception as e:
            print(f"FTP List Error: {e}")
            raise e

    async def download_file(self, remote_name, local_path):
        return await asyncio.to_thread(self._download_file_blocking, remote_name, local_path)
        
    def _download_file_blocking(self, remote_name, local_path):
        try:
            with FTP(self.ip, timeout=5) as ftp:
                ftp.login(self.username, self.password)
                with open(local_path, "wb") as f:
                    ftp.retrbinary(f"RETR {remote_name}", f.write)
                try:
                    ftp.quit()
                except:
                    pass
            return True
        except Exception as e:
            print(f"FTP Download Error: {e}")
            raise e

    async def upload_file(self, local_path, remote_name):
        return await asyncio.to_thread(self._upload_file_blocking, local_path, remote_name)
        
    def _upload_file_blocking(self, local_path, remote_name):
        try:
            with FTP(self.ip, timeout=5) as ftp:
                ftp.login(self.username, self.password)
                with open(local_path, "rb") as f:
                    ftp.storbinary(f"STOR {remote_name}", f)
                try:
                    ftp.quit()
                except:
                    pass
            return True
        except Exception as e:
            print(f"FTP Upload Error: {e}")
            raise e

    async def delete_remote_file(self, remote_name):
        return await asyncio.to_thread(self._delete_remote_file_blocking, remote_name)
        
    def _delete_remote_file_blocking(self, remote_name):
        try:
            with FTP(self.ip, timeout=5) as ftp:
                ftp.login(self.username, self.password)
                ftp.delete(remote_name)
                try:
                    ftp.quit()
                except:
                    pass
            return True
        except Exception as e:
            print(f"FTP Delete Error: {e}")
            raise e
