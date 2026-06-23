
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
