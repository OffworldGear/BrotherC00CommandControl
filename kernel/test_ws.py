import asyncio
import websockets
import json

async def test_ws():
    async with websockets.connect('ws://127.0.0.1:9090/ws') as ws:
        msg = await ws.recv()
        data = json.loads(msg)
        print(f"Mode: {data.get('machine_mode_text')}")
        print(f"Alarm status: {data.get('machine_alarm')}")
        print(f"Active alarms: {data.get('active_alarms')}")

asyncio.run(test_ws())
