import sqlite3
import os
from typing import List, Dict, Any, Optional

class ToolDatabaseInterface:
    def get_tool(self, tool_number: int) -> Optional[Dict[str, Any]]:
        raise NotImplementedError()
        
    def get_all_tools(self) -> List[Dict[str, Any]]:
        raise NotImplementedError()
        
    def save_tool(self, tool_data: Dict[str, Any]) -> None:
        raise NotImplementedError()
        
    def delete_tool(self, tool_number: int) -> None:
        raise NotImplementedError()
        
    def get_magazine_state(self) -> Dict[int, Optional[int]]:
        raise NotImplementedError()
        
    def update_magazine_pocket(self, pocket_number: int, tool_number: Optional[int]) -> None:
        raise NotImplementedError()
        
    def save_profile(self, name: str, description: str, pocket_mapping: Dict[int, Optional[int]]) -> int:
        raise NotImplementedError()
        
    def get_profiles(self) -> List[Dict[str, Any]]:
        raise NotImplementedError()
        
    def get_profile_pockets(self, profile_id: int) -> Dict[int, Optional[int]]:
        raise NotImplementedError()
        
    def delete_profile(self, profile_id: int) -> None:
        raise NotImplementedError()
        
    def get_tool_groups(self) -> Dict[int, List[int]]:
        raise NotImplementedError()
        
    def update_tool_group(self, group_number: int, tool_numbers: List[int]) -> None:
        raise NotImplementedError()

    def get_setting(self, key: str, default: Any = None) -> Any:
        raise NotImplementedError()
        
    def set_setting(self, key: str, value: str) -> None:
        raise NotImplementedError()

class SQLiteToolDatabase(ToolDatabaseInterface):
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
        
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 1. Master Library (99 tools)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS master_library (
                    tool_number INTEGER PRIMARY KEY CHECK(tool_number >= 1 AND tool_number <= 99),
                    name TEXT NOT NULL,
                    diameter REAL DEFAULT 0.0,
                    flutes INTEGER DEFAULT 1,
                    length_offset REAL DEFAULT 0.0,
                    wear_offset REAL DEFAULT 0.0,
                    max_life_minutes REAL DEFAULT 0.0,
                    current_life_minutes REAL DEFAULT 0.0,
                    notes TEXT
                )
            ''')
            
            # 2. Magazine State (21 pockets)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS magazine_state (
                    pocket_number INTEGER PRIMARY KEY CHECK(pocket_number >= 1 AND pocket_number <= 21),
                    tool_number INTEGER,
                    FOREIGN KEY(tool_number) REFERENCES master_library(tool_number) ON DELETE SET NULL
                )
            ''')
            
            # Populate magazine pockets if they don't exist
            for p in range(1, 22):
                cursor.execute('''
                    INSERT OR IGNORE INTO magazine_state (pocket_number, tool_number)
                    VALUES (?, NULL)
                ''', (p,))
                
            # 3. Profiles
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    description TEXT
                )
            ''')
            
            # 4. Profile Pockets mapping
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS profile_pockets (
                    profile_id INTEGER,
                    pocket_number INTEGER CHECK(pocket_number >= 1 AND pocket_number <= 21),
                    tool_number INTEGER,
                    PRIMARY KEY(profile_id, pocket_number),
                    FOREIGN KEY(profile_id) REFERENCES profiles(id) ON DELETE CASCADE,
                    FOREIGN KEY(tool_number) REFERENCES master_library(tool_number) ON DELETE SET NULL
                )
            ''')
            
            # 5. Tool Groups mapping
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS tool_groups (
                    group_number INTEGER,
                    tool_number INTEGER,
                    PRIMARY KEY (group_number, tool_number),
                    FOREIGN KEY(tool_number) REFERENCES master_library(tool_number) ON DELETE CASCADE
                )
            ''')
            
            # 6. App Settings
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            ''')
            conn.commit()

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT value FROM app_settings WHERE key = ?', (key,))
            row = cursor.fetchone()
            if row:
                return row['value']
            return default
            
    def set_setting(self, key: str, value: str) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO app_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            ''', (key, value))
            conn.commit()

    def get_tool(self, tool_number: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM master_library WHERE tool_number = ?", (tool_number,)).fetchone()
            return dict(row) if row else None

    def get_all_tools(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM master_library ORDER BY tool_number ASC").fetchall()
            return [dict(r) for r in rows]

    def save_tool(self, tool_data: Dict[str, Any]) -> None:
        with self._get_connection() as conn:
            conn.execute('''
                INSERT INTO master_library (tool_number, name, diameter, flutes, length_offset, wear_offset, max_life_minutes, current_life_minutes, notes)
                VALUES (:tool_number, :name, :diameter, :flutes, :length_offset, :wear_offset, :max_life_minutes, :current_life_minutes, :notes)
                ON CONFLICT(tool_number) DO UPDATE SET
                    name = excluded.name,
                    diameter = excluded.diameter,
                    flutes = excluded.flutes,
                    length_offset = excluded.length_offset,
                    wear_offset = excluded.wear_offset,
                    max_life_minutes = excluded.max_life_minutes,
                    current_life_minutes = excluded.current_life_minutes,
                    notes = excluded.notes
            ''', tool_data)
            conn.commit()

    def delete_tool(self, tool_number: int) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM master_library WHERE tool_number = ?", (tool_number,))
            conn.commit()

    def get_magazine_state(self) -> Dict[int, Optional[int]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT pocket_number, tool_number FROM magazine_state ORDER BY pocket_number ASC").fetchall()
            return {r["pocket_number"]: r["tool_number"] for r in rows}

    def update_magazine_pocket(self, pocket_number: int, tool_number: Optional[int]) -> None:
        with self._get_connection() as conn:
            conn.execute("UPDATE magazine_state SET tool_number = ? WHERE pocket_number = ?", (tool_number, pocket_number))
            conn.commit()

    def save_profile(self, name: str, description: str, pocket_mapping: Dict[int, Optional[int]]) -> int:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Upsert profile
            cursor.execute('''
                INSERT INTO profiles (name, description)
                VALUES (?, ?)
                ON CONFLICT(name) DO UPDATE SET description = excluded.description
            ''', (name, description))
            
            profile_id = cursor.lastrowid
            if not profile_id:
                # If conflicting, fetch the existing ID
                row = cursor.execute("SELECT id FROM profiles WHERE name = ?", (name,)).fetchone()
                profile_id = row["id"]
                
            # Clear old pockets for this profile
            cursor.execute("DELETE FROM profile_pockets WHERE profile_id = ?", (profile_id,))
            
            # Insert new mapping
            for pocket_number, tool_number in pocket_mapping.items():
                if tool_number is not None:
                    cursor.execute('''
                        INSERT INTO profile_pockets (profile_id, pocket_number, tool_number)
                        VALUES (?, ?, ?)
                    ''', (profile_id, pocket_number, tool_number))
            conn.commit()
            return profile_id

    def get_profiles(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM profiles ORDER BY name ASC").fetchall()
            return [dict(r) for r in rows]

    def get_profile_pockets(self, profile_id: int) -> Dict[int, Optional[int]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT pocket_number, tool_number FROM profile_pockets WHERE profile_id = ?", (profile_id,)).fetchall()
            mapping = {p: None for p in range(1, 22)}
            for r in rows:
                mapping[r["pocket_number"]] = r["tool_number"]
            return mapping

    def delete_profile(self, profile_id: int) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            conn.commit()

    def get_tool_groups(self) -> Dict[int, List[int]]:
        with self._get_connection() as conn:
            rows = conn.execute("SELECT group_number, tool_number FROM tool_groups ORDER BY group_number ASC, tool_number ASC").fetchall()
            groups = {}
            for r in rows:
                g = r["group_number"]
                if g not in groups:
                    groups[g] = []
                groups[g].append(r["tool_number"])
            return groups

    def update_tool_group(self, group_number: int, tool_numbers: List[int]) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM tool_groups WHERE group_number = ?", (group_number,))
            for t in tool_numbers:
                cursor.execute("INSERT INTO tool_groups (group_number, tool_number) VALUES (?, ?)", (group_number, t))
            conn.commit()
