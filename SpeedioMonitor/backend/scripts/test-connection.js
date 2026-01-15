
import net from 'net';

const HOST = '192.168.86.201';
const PORT = 10000;

console.log(`Attempting to connect to Brother Speedio at ${HOST}:${PORT}...`);

const client = new net.Socket();

client.setTimeout(5000); // 5 second timeout

client.connect(PORT, HOST, () => {
    console.log('✅ Connected successfully!');
    console.log('Sending Status Query (%01)...');
    // Standard Brother Protocol Type 2 Query: % + C(md) + R(ead) + P(lc) + ... example
    // Based on manual, let's try a basic handshake or just see if it accepts connection first.
    // We will send a known safe read command if possible, or just hold connection.

    // For now, valid connection is enough to prove network path.
    // client.write('%CR.....\r\n'); 

    client.end(); // Close immediately for this test
});

client.on('data', (data) => {
    console.log('Received: ' + data.toString());
    client.destroy(); // kill client after server's response
});

client.on('close', () => {
    console.log('Connection closed');
});

client.on('error', (err) => {
    console.error('❌ Connection Error:', err.message);
    console.error('Hint: Check IP address, cable, and "Active Discovery" settings on C00.');
});

client.on('timeout', () => {
    console.error('❌ Connection Timed Out. Host unreachable.');
    client.destroy();
});
