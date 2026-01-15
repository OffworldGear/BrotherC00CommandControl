
from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import asyncio
import os
from contextlib import asynccontextmanager

# Import our custom modules
from connection_manager import SpeedioConnection

# Global Connection Instance
machine = SpeedioConnection(ip="192.168.86.202", nc_port=10000, plc_port=20000)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Starting Speedio Backend...")
    # Start the persistent connection loops
    asyncio.create_task(machine.connect_loop())
    asyncio.create_task(machine.data_polling_loop())
    yield
    # Shutdown
    print("🛑 Shutting down...")
    await machine.disconnect()

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Get absolute path to the static folder (one level up, then frontend/static logic? 
# We'll put static files in a 'static' folder next to main.py for simplicity)
static_path = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(static_path):
    os.makedirs(static_path)

app.mount("/static", StaticFiles(directory=static_path), name="static")

@app.get("/")
async def read_index():
    # Serve index.html from static
    return FileResponse(os.path.join(static_path, "index.html"))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            # Send latest machine state to client every 100ms
            if machine.connected:
                data = machine.get_latest_state()
                await websocket.send_json(data)
            else:
                await websocket.send_json({
                    "status": "disconnected", 
                    "error": machine.last_error, 
                    # Echo mock data if disconnected so user sees SOMETHING in the UI? 
                    # No, let's be honest about connection status.
                    "pos": {"x": 0.0, "y": 0.0, "z": 0.0} 
                })
            
            await asyncio.sleep(0.1)
    except Exception as e:
        print(f"WebSocket Client Disconnected: {e}")
