# Brother Speedio Port 10000 Parameter Guide

This document defines the accessible parameters, registers, and commands for the Brother Speedio C00 controller via Port 10000 (NC Protocol Type 2).

## 1. NC System & Macro Variables
Access Header: **`MCNM`** (Macro) or **`POSN`** (Position).

| Data Name | Address / Range | R/W | Description |
| :--- | :--- | :--- | :--- |
| **Common Variables** | `#100` - `#199` | R/W | Volatile User Macros (Clears on power off). |
| **Common Variables** | `#500` - `#999` | R/W | Non-Volatile User Macros (Persistent). |
| **Interface Inputs** | `#1000` - `#1031` | R | PLC to NC Interface (32-bit). |
| **Interface Outputs** | `#1100` - `#1131` | R/W | NC to PLC Interface (32-bit). |
| **Work Offset (G54)** | `#5201` - `#5204` | R/W | G54 X, Y, Z, 4th Axis. |
| **Current Position** | `#5021` - `#5024` | R | Machine Coordinate (Absolute). |
| **Work Position** | `#5041` - `#5044` | R | Work Coordinate (Relative to G54). |
| **Tool Length** | `#10001` - `#10099` | R/W | Tool Length Offset. |
| **Tool Diameter** | `#12001` - `#12099` | R/W | Tool Radius/Dia Offset. |
| **Alarm Signal** | `#3000` | W | Generate Alarm (Stops machine). |
| **Timer** | `#3001`, `#3002` | R/W | System Timer (ms). |
| **Mirror Image** | `#3007` | R | Mirror Image Status. |

*Usage:* `RED MCNM 500     00` (Read Macro #500).

---

## 2. PLC Internal Data (Global Object Memory)
Access Header: **`PLCD`** (Signal Read).

### A. Internal Status & Mode (BX/BDX Registers)
| Data Name | Address | Description |
| :--- | :--- | :--- |
| **Manual Mode** | `BX120` | ON if Manual Mode. |
| **MDI Mode** | `BX121` | ON if MDI Mode. |
| **Memory Mode** | `BX122` | ON if Memory (Auto) Mode. |
| **Edit Mode** | `BX123` | ON if Edit Mode. |
| **Automatic Op** | `BX153` | ON during automatic operation. |
| **Running** | `BX154` | ON when program is actually running (STL). |
| **Stop Status** | `BX12C` | ON when machine is stopped. |
| **Emergency Stop** | `BX022` | ON during E-Stop. |
| **Alarm (Level 1)** | `BX115` | ON if system alarm present. |
| **Door Open** | `BX297` | ON if door is open. |
| **Spindle Speed** | `BDX098` | Current Spindle RPM (Integer). |
| **Spindle Load** | `BDX101` | Spindle Torque Monitor (0.1%). |
| **Program No.** | `BDX128` | Currently selected Program Number. |
| **Parts Count** | `A01` | Workpiece Counter. |

### B. Physical Inputs (X)
| Address | Symbol | Description |
| :--- | :--- | :--- |
| **X006** | `PRO64` | Hyd. Pressure Switch 1. |
| **X00A-D** | `SEAT1-4` | Seat Detectors 1-4. |
| **X00E** | `ROBOT MAN` | Robot Manual Switch. |
| **X00F** | `RBT CLP` | Robot Clamp Signal. |
| **X010** | `RBT UCLP` | Robot Unclamp Signal. |
| **X011** | `RBT INT` | Robot Interference. |
| **X014** | `RBT START` | Robot Cycle Start. |
| **X028** | `EXER22` | Door Open Request. |

### C. Physical Outputs (Y)
| Address | Symbol | Description |
| :--- | :--- | :--- |
| **Y001** | `CLAMP 1` | Fixture Clamp 1. |
| **Y002** | `UNCLP 1` | Fixture Unclamp 1. |
| **Y00B** | `RBT RDY` | Robot Ready to Load. |
| **Y00C** | `RBT CLP OK`| Robot Clamp Confirm. |
| **Y012** | `RBT DOOR` | Robot Door Open Confirm. |
| **Y065** | `RED` | Red Signal Tower. |
| **Y063** | `GRN` | Green Signal Tower. |

---

## 3. Remote Control Commands
Prerequisite: User Parameter `Remote operation` = `1: Valid`.

| Function | Header | Message / Data | Description |
| :--- | :--- | :--- | :--- |
| **Select Program** | `CHG PROG` | `####    ` | Selects Main program. |
| **Cycle Start** | `MEM START`| `ON      ` | Simulates Green Button. |
| **Cycle Stop** | `MEM STOP` | `ON      ` | Simulates Feed Hold (Red Button). |
| **Reset** | `WRT KEY` | `RESET   ` | Sends Reset key. |
| **Change Mode** | `CHG MODE` | `MEM     ` | Switch to Memory Mode. |
| **Change Mode** | `CHG MODE` | `MNL     ` | Switch to Manual Mode. |
| **Tool Change** | `CHG MAG` | `M 00 ## ` | Request ATC to Tool ##. |

---

## 4. Data Bank Transfer
Access Header: **`RED`** / **`WRT`**.

| Data Bank Name | File Name | Description |
| :--- | :--- | :--- |
| **Program** | `O####` | NC Program data. |
| **Tool Data** | `TOLN M0` | Tool Data. |
| **Work Zero** | `POSN M0` | Work Offset Data. |
| **User Param** | `UPRC M0` | User Parameters. |

---

## 5. Protocol Summary (Port 10000)

*   **Structure:** `% C [CMD] [FUNC] [MSG] [RES] \r\n [CHK] %`
*   **Checksum:** `sum(bytes) % 16` (Decimal 2-digit).
*   **Padding:** Strict space padding required for all fields.
*   **Line Ending:** Machine expects `CR,LF` (`\r\n`).
