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
    
    writer.write(payload.encode('ascii'))
    await writer.drain()
    
    try:
        response = await asyncio.wait_for(reader.read(1024), timeout=2.0)
        print(f'Sending {arg_str} -> {response[:50]}')
    except:
        print(f'Sending {arg_str} -> Timeout/Error')
    
    writer.close()
    await writer.wait_closed()

async def main():
    await test_command('TOLCM1')
    await test_command('TOLCM0')
    await test_command('TOLSM0')
    await test_command('ATCTL')

asyncio.run(main())
