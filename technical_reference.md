# Brother Speedio Technical Reference & Protocol Review

## 1. Successful Packet Structure
The communication uses **NC Communication Device Protocol Type 2**.
Below is the exact byte-level breakdown of a successful Request Packet (`RED` command) sent to the machine.

**Example Command:** Read Register `BDX 0098`

| Segment | Value | Length | Description |
| :--- | :--- | :--- | :--- |
| **Start Char** | `%` | 1 byte | Protocol Start Marker |
| **Circuit** | `C` | 1 byte | Circuit Identifier (Fixed) |
| **Command** | `RED` | 3 bytes | Read Command |
| **Function** | `PLCD` | 4 bytes | PLC Data Read (Single Register) |
| **Argument** | `BDX 0098` | 8 bytes | Register Address. **Critical:** Must be padded to 8 chars. |
| **Reserve** | `  ` | 2 bytes | Two spaces (Reserve field) |
| **Terminator 1** | `\r` | 1 byte | Carriage Return (included in checksum calc) |
| **Terminator 2** | `\n` | 1 byte | Line Feed (sent on wire, excluded from calc) |
| **Checksum** | `XX` | 2 bytes | **Modulo 16** Checksum of (Header[1:] + `\r`) |
| **End Char** | `%` | 1 byte | Protocol End Marker |

**Total Wire Length:** ~24 bytes (depending on implementation details of newlines).

### Checksum Calculation (The "Hidden" Rule)
The manual implies a Hex Sum, but empirical testing confirmed the machine requires a **Modulo 16** checksum.
*   **Formula:** `sum(ASCII values of Header[1:] + "\r") % 16`
*   **Format:** Formatted as 2-digit decimal (e.g., `03`, `14`).

---

## 2. Challenges & Resolutions (Lessons Learned)

### Challenge 1: Port Mismatch (Text vs. Binary)
*   **Issue:** Requests to Port 20000 (PLC Port) timed out or returned no data.
*   **Root Cause:** Port 20000 uses a binary proprietary protocol for the Brother PLC Programming Software. It ignored our ASCII text commands.
*   **Resolution:** Switched to **Port 10000 (NC Port)**. This port acts as a Gateway, accepting ASCII Protocol Type 2 commands and proxying them to the internal PLC.

### Challenge 2: Batch Reading Failure (`PLCR`)
*   **Issue:** Requests using `%CREDPLCR` (Batch Read) returned empty responses or EOF on Port 10000.
*   **Root Cause:** The Gateway implementation on Port 10000 seemingly does not fully support the `PLCR` extension or requires a handshake we lack.
*   **Resolution:** Reverted to **`PLCD` (Single Read)** in a tight asyncio loop. While chatty, it proved reliable.

### Challenge 3: Alarm 7522 (Error 30)
*   **Issue:** Polling `X` (Input) and `Y` (Output) signals directly (e.g., `X 01EA`) triggered "Receive Command Abnormal End" alarms on the controller.
*   **Root Cause:** Protocol restriction on Port 10000 regarding direct IO polling via PLCD.
*   **Resolution:** Disabled polling for `X` and `Y` signals. We rely on `BDX` registers which map to the relevant data.

### Challenge 4: Data Scaling
*   **Issue:** Position values were "order of magnitude" too large (e.g., showing `28345` for `2.8345`).
*   **Root Cause:** The machine was set to Submicron mode (0.1 µm resolution).
*   **Resolution:** Applied a scaling factor of **0.0001** to all Position signals.

---

## 3. Required Machine Settings (Brother Speedio)

For this application to function, the machine must be configured as follows:

| Setting | Value | Notes |
| :--- | :--- | :--- |
| **Port** | `10000` | The NC Port (TCP). |
| **Protocol** | `Level 2` | "Computer Link" or "Protocol Type 2" enabled. |
| **Line Ending** | `CR,LF` | Machine must expect/send CR+LF. |
| **IP Address** | `Static` | Must match `config` (e.g., `192.168.86.202`). |

---

## 4. Application Architecture

### File: `backend/connection_manager.py` (The Core)
*   **Role:** Manages the TCP connection and the Polling Loop.
*   **Key Method:** `poll_group(config)`
    1.  Opens a specialized asyncio stream to Port 10000.
    2.  Iterates through the list of requested signals.
    3.  Constructs the `PLCD` packet.
    4.  Sends -> Awaits Response -> Parses.
    5.  Clamps logic (e.g., `max(0, rpm)`) and Scales logic (`* 0.0001`).
    6.  Updates `self.state`.
    7.  **Crucial:** Sets `self.nc_connected = True` to signal validity.

### File: `backend/main.py` (The Server)
*   **Role:** FastAPI server handling the Frontend.
*   **WebSockets:** Broadcasts the `machine.state` JSON object to the web UI every 100ms.
*   **Static Files:** Serves the `index.html` and `app.js`.

### File: `frontend/app.js` (The Validator)
*   **Role:** Visualizes the data.
*   **Logic:**
    *   Connects WebSocket.
    *   Parses incoming JSON.
    *   Updates text content of IDs (`pos_x`, `spindle_load`).
    *   Toggles "Connected/Disconnected" badge based on status field.
