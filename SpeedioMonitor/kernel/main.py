
from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import asyncio
import os
import sys
from contextlib import asynccontextmanager

# Force UTF-8
sys.stdout.reconfigure(encoding='utf-8')

# Import custom modules
from connection_manager import SpeedioConnection
from tool_db import SQLiteToolDatabase
from pydantic import BaseModel
from typing import Optional, Dict, List

db_path = os.path.join(os.path.dirname(__file__), "speedio_log.db")
db = SQLiteToolDatabase(db_path)

# Pydantic models for Tool API
class ToolModel(BaseModel):
    tool_number: int
    name: str
    diameter: float = 0.0
    flutes: int = 1
    length_offset: float = 0.0
    wear_offset: float = 0.0
    max_life_minutes: float = 0.0
    current_life_minutes: float = 0.0
    notes: Optional[str] = ""

class MagazinePocketModel(BaseModel):
    tool_number: Optional[int]

class ProfileModel(BaseModel):
    name: str
    description: Optional[str] = ""
    pocket_mapping: Dict[int, Optional[int]]

class GroupModel(BaseModel):
    tool_numbers: List[int]


# Global Connection Instance
machine = SpeedioConnection(ip="192.168.86.202", nc_port=10000, plc_port=20000)

# Global Tasks for Shutdown Management
background_tasks = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Starting Speedio Backend...")
    
    # Create Tasks and Store References
    # Create Tasks and Store References
    t2 = asyncio.create_task(machine.data_polling_loop())
    background_tasks.append(t2)
    
    yield
    
    # Shutdown
    print("🛑 Shutting down...")
    
    # Cancel Background Tasks
    for task in background_tasks:
        task.cancel()
        
    # Wait for them to finish (they will raise CancelledError)
    await asyncio.gather(*background_tasks, return_exceptions=True)
    
    # Disconnect Machine
    await machine.disconnect()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static Files
static_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "monitor", "static"))
if not os.path.exists(static_path):
    os.makedirs(static_path)

app.mount("/static", StaticFiles(directory=static_path), name="static")

@app.get("/")
async def read_index():
    return FileResponse(os.path.join(static_path, "index.html"))

# --- Tool Library REST API ---

@app.get("/api/tools")
def get_tools():
    return db.get_all_tools()

@app.post("/api/tools")
def save_tool(tool: ToolModel):
    db.save_tool(tool.dict())
    return {"status": "success"}

@app.delete("/api/tools/{tool_number}")
def delete_tool(tool_number: int):
    db.delete_tool(tool_number)
    return {"status": "success"}

@app.get("/api/magazine")
def get_magazine():
    # Return both the active pocket state and join it with tool info if available
    state = db.get_magazine_state()
    tools = {t["tool_number"]: t for t in db.get_all_tools()}
    result = []
    for pocket, tool_num in state.items():
        tool_info = tools.get(tool_num) if tool_num else None
        result.append({
            "pocket_number": pocket,
            "tool_number": tool_num,
            "tool_info": tool_info
        })
    return result

@app.post("/api/magazine/{pocket_number}")
def update_magazine(pocket_number: int, data: MagazinePocketModel):
    db.update_magazine_pocket(pocket_number, data.tool_number)
    return {"status": "success"}

@app.get("/api/profiles")
def get_profiles():
    return db.get_profiles()

@app.get("/api/profiles/{profile_id}/pockets")
def get_profile_pockets(profile_id: int):
    return db.get_profile_pockets(profile_id)

@app.post("/api/profiles")
def save_profile(profile: ProfileModel):
    profile_id = db.save_profile(profile.name, profile.description, profile.pocket_mapping)
    return {"status": "success", "profile_id": profile_id}

@app.post("/api/profiles/{profile_id}/apply")
def apply_profile(profile_id: int):
    mapping = db.get_profile_pockets(profile_id)
    for pocket, tool_num in mapping.items():
        db.update_magazine_pocket(pocket, tool_num)
    return {"status": "success"}

@app.delete("/api/profiles/{profile_id}")
def delete_profile(profile_id: int):
    db.delete_profile(profile_id)
    return {"status": "success"}

@app.get("/api/groups")
def get_groups():
    return db.get_tool_groups()

@app.post("/api/groups/{group_number}")
def update_group(group_number: int, data: GroupModel):
    db.update_tool_group(group_number, data.tool_numbers)
    return {"status": "success"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            if machine.connected:
                data = machine.get_latest_state()
                await websocket.send_json(data)
            else:
                await websocket.send_json({
                    "status": "disconnected", 
                    "error": machine.last_error, 
                    "pos": {"x": 0.0, "y": 0.0, "z": 0.0} 
                })
            
            await asyncio.sleep(0.1)
    except Exception as e:
        print(f"WebSocket Client Disconnected: {e}")

if __name__ == "__main__":
    import uvicorn
    
    # Explicitly check for websockets lib availability
    try:
        import websockets
        print(f"✅ 'websockets' library found: {websockets.__version__}")
    except ImportError:
        print("⚠️ 'websockets' library NOT found. WebSocket connections may fail.")

    # Run Uvicorn
    # Enforce ws="websockets" to ensure it uses the installed library
    uvicorn.run(app, host="0.0.0.0", port=9090, ws="websockets")
