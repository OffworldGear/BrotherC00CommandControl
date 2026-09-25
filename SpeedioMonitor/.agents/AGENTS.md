# SpeedioMonitor Communication Rules

This document outlines the strict rules and protocols for communicating with the Brother C00 CNC Controller. Agents working on this project MUST adhere to these rules to prevent controller crashes (e.g., CM7522 alarms) and ensure reliable data retrieval.

## 1. Data Source Prioritization
- **Native TCP Protocol (Port 10000)**: This is the **primary and preferred** method for fetching data. Use this for high-speed (5Hz) continuous polling.
- **HTML Scraping (Port 80)**: Use this **ONLY** for data that is physically impossible to fetch via native registers (e.g., machine `ALARM` state, `MEM (AUTO)` state), or if native fetching proves unstable. It runs in a slow background loop (e.g., 2.0s) to avoid overloading the machine's web server.
- **FTP (Port 21)**: Use this **strictly on-demand** (e.g., when the user manually clicks "Sync"). **NEVER** use FTP for continuous polling, as it is unstable, locks up the machine thread, and causes crashes.

## 2. Available Data by Source

### A. Native TCP Protocol (High-Speed Polling)
- **Available**: `BDX` registers (Word data) and `BDXL` registers (Long Word data). This includes X/Y/Z positions, Spindle RPM/Load, Tool life, wear, length offsets, running block numbers, program numbers.
- **Unavailable**: String data (e.g., Tool Names/Descriptions like "Flat Endmill"). `BX` Relay status bits (e.g., Auto Mode `BX153`) cannot be reliably read using standard Protocol Type 2 commands and will throw `02 Parameter Error` or read as the wrong bitmask from overlapping `BDX` registers. Do not poll relay bits over TCP.
- **Tool Library Sync via Native**: The `%CLOD` command (e.g., `%CLODTOLS    `) for reading files natively over TCP **returns `02 Parameter Error`** and crashes the TCP loop. Do not use native TCP for file transfers or tool syncs.

### B. HTML Scraping (`running_log` / HTTP)
- **Available**: Machine Modes (`MEM`, `MDI`, `JOG`), Alarm status (`ALARM`, `IDLE`). Use `BeautifulSoup` to scrape the `running_log` quietly in the background to handle the state variables that cannot be polled via `BX` relays.
- **Unavailable**: High-speed real-time positions or tool offset telemetry (it is too slow).

### C. FTP File Transfer (On-Demand Sync)
- **Available**: Tool Names (Descriptions), Magazine Pocket mappings, Group lists, and Tool offsets.
- **Files**:
  - `TOLS.NC` or `TOLSM1.NC` (Tool offsets, descriptions, current life, limits)
  - `ATCTL.NC` (Magazine pocket mappings)
  - `TOLCM1.NC` (Groups)
- **Constraint**: Must only be executed asynchronously via the `/api/tools/sync` endpoint when triggered manually.

## 3. TCP Protocol Type 2 Syntax Rules (Port 10000)

When constructing command strings for `send_command_session` or testing over raw sockets, follow these formatting constraints **exactly**. Failure to do so will result in `CM7522 Format Error` on the machine.

### Frame Format
`%` + `C` + `[Command Type]` + `[Function]` + `[Argument]` + `\r\n` + `[Checksum]` + `%`

### Address Formatting (CRITICAL)
- **Data Name**: `BDX ` (Note the trailing space, length 4) or `BDXL` (length 4).
- **Address String**: 4 characters.
  - For `BDX` (16-bit word): Use **DECIMAL** (e.g., `0144`).
  - For `BDXL` (32-bit word): Use **EVEN HEXADECIMAL** (e.g., `0000` for X-axis, `0062` for Spindle RPM).
- **Padding / Argument Length**: The argument (`arg`) sent to `RED` functions MUST be exactly **10 characters long** (Data Name [4] + Address [4] + Padding [2]).
  - Examples of valid `arg` values:
    - `"BDX 0144  "` (16-bit Spindle Tool)
    - `"BDX 0000  "` (16-bit X-axis lower word)
    - `"BDXL0000  "` (32-bit X-axis)
    - `"BDX 013002"` (Read 2 consecutive words starting at BDX 0130)

### Checksum Calculation
The Checksum is calculated as `SUM % 16` formatted as `%02d` (a 2-digit decimal string).
**CRITICAL**: The payload to sum MUST include the `C` from the header, but exclude the leading `%`.
*Correct Summation Payload*: `C` + `RED` + `PLCD` + `BDX 0000  ` + `\r`

*Python implementation:*
```python
payload_for_checksum = header[1:] + "\r" # header is '%CREDPLCDBDX 0000  '
chk = sum(payload_for_checksum.encode('ascii')) % 16
payload = f"{header}\r\n{chk:02d}%"
```
