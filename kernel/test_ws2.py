import asyncio
import websockets
import json

async def test_ws():
    async with websockets.connect('ws://127.0.0.1:9090/ws') as ws:
        msg = await ws.recv()
        data = json.loads(msg)
        print('Available Keys in stream:', list(data.keys()))
        print(f'Program: {data.get("program_number")}, Running: {data.get("program_running")}')

asyncio.run(test_ws())
