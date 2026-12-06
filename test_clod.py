import asyncio
import socket

def compute_checksum(payload_str):
    total = sum(payload_str.encode('ascii'))
    return f'{total % 16:02d}'

async def test_command(arg_str):
    ip = '192.168.86.202'
    port = 10000
    reader, writer = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout=2.0)
    
    arg_padded = f'{arg_str:<8}'[:8]
    header = f'%CREDCLOD{arg_padded}  '
    payload_for_checksum = header[1:] + '\r'
    chk = compute_checksum(payload_for_checksum)
    payload = f'{header}\r\n{chk}%'
    print(f'Sending: {repr(payload)}')
    
    writer.write(payload.encode('ascii'))
    await writer.drain()
    
    response = b''
    while True:
        try:
            chunk = await asyncio.wait_for(reader.read(1024), timeout=2.0)
            if not chunk: break
            response += chunk
            if b'%' in chunk: break
        except asyncio.TimeoutError:
            break
    print(f'Response length: {len(response)}')
    print(f'Response start: {repr(response[:100])}')
    
    writer.close()
    await writer.wait_closed()

asyncio.run(test_command('TOLSM1'))
