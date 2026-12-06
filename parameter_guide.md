# Brother Speedio Port 10000 Comprehensive Parameter Guide

This document is the master directory for all readable and writable parameters, registers, and variables on the Brother Speedio S500 X2 C00 controller accessible via Port 10000 (NC Protocol Type 2) or FTP.

---

## 1. Parameter Access Protocol & Commands

All parameters are read and written using structured commands wrapped in `%` envelopes with a Modulo-16 checksum.

*   **Individual Register Read (`RED PLCD`):** Reads one PLC register (BX, BDX, D, X, Y).
    *   *Command Format:* `%CREDPLCD[arg_padded]  \r\n[chk]%`
    *   *Padded Argument:* 8-character string padded with spaces (e.g., `BDX0098 ` or `BX0153  `).
*   **Macro Variable Read (`RED MCNM`):** Reads G-code macro variables (volatile, non-volatile, or interface).
    *   *Command Format:* `%CREDMCNM[address_padded]  \r\n[chk]%`
*   **Coordinate Position Read (`RED POSN`):** Reads current absolute/work coordinates.
*   **Data Bank Transfers (`RED [File Name]`):** Reads database files like tool libraries (`TOLN M0`) or work offsets (`POSN M0`).

---

## 2. Parameter Address Formats

| Signal Type | Address Format | Representation | Range | Padded Command Example |
| :--- | :--- | :--- | :--- | :--- |
| **BX** | `BXnnnn` | PLC Bit Flag (0 or 1) | `0` to `999` (Decimal) | `BX0153  ` |
| **BDX** | `BDXnnnn` | PLC Word Register (16-bit) | `0` to `303` (Decimal) | `BDX0098 ` |
| **D** | `Dnnnn` | PLC Internal Data Word | `0` to `999` (Decimal) | `D0000   ` |
| **X** | `Xnnnn` | External Input Bit | `0000` to `03FF` (Hex) | `X0006   ` |
| **Y** | `Ynnnn` | External Output Bit | `0000` to `03FF` (Hex) | `Y0063   ` |
| **#Macro** | `#nnnnn` | NC G-Code Macro Variable | `#100` to `#12499` (Dec) | `MCNM 500  ` |

---

## 3. PLC internal registers (BDX - 16/32-bit Words)
These represent continuous numeric parameters monitored by the PLC.
*Note: 32-bit parameters are split across two consecutive BDX registers. Combine Low (first) and High (second) words to form the final 32-bit value.*

| Register | Data Name | Type | Unit / Format | Default Poll | Log Policy | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BDX000–001** | `x_axis_pos` | 32-bit | `0.001 mm` | 2s | `never` | Machine coordinate (Absolute) for X-axis |
| **BDX002–003** | `y_axis_pos` | 32-bit | `0.001 mm` | 2s | `never` | Machine coordinate (Absolute) for Y-axis |
| **BDX004–005** | `z_axis_pos` | 32-bit | `0.001 mm` | 2s | `never` | Machine coordinate (Absolute) for Z-axis |
| **BDX056** | `x_servo_load` | 16-bit | `0.1%` torque | 1s | `on_change` | X-axis servo load torque (Threshold: 5%) |
| **BDX057** | `y_servo_load` | 16-bit | `0.1%` torque | 1s | `on_change` | Y-axis servo load torque (Threshold: 5%) |
| **BDX058** | `z_servo_load` | 16-bit | `0.1%` torque | 1s | `on_change` | Z-axis servo load torque (Threshold: 5%) |
| **BDX098–099** | `spindle_rpm` | 32-bit | `RPM` (min⁻¹) | 1s | `on_change` | Current spindle speed (Threshold: 10 RPM) |
| **BDX101** | `spindle_load` | 16-bit | `0.1%` torque | 1s | `on_change` | Current spindle load torque (Threshold: 5%) |
| **BDX128** | `active_program` | 16-bit | Integer | 5s | `on_change` | Currently selected NC Program Number |
| **BDX142–143** | `running_block` | 32-bit | Integer | 2s | `never` | Active G-code sequence block number (N-line) |

---

## 4. PLC status flags (BX - 1-bit Signals)
Binary status indicators mapping the machine operating mode, cycle status, and safety state.

| Register | Data Name | Type | Expected Value | Default Poll | Log Policy | Description |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BX022** | `e_stop` | Bit | `1: Tripped` | 2s | `on_change` | Emergency Stop status |
| **BX100** | `nc_ok` | Bit | `1: Ready` | 5s | `on_change` | NC preparation completed |
| **BX115** | `alarm_active` | Bit | `1: Alarm On` | 1s | `on_change` | System Alarm active (trips red beacon) |
| **BX120** | `mode_manual` | Bit | `1: Active` | 2s | `on_change` | Operator control panel is in Manual mode |
| **BX121** | `mode_mdi` | Bit | `1: Active` | 2s | `on_change` | Operator control panel is in MDI mode |
| **BX122** | `mode_memory` | Bit | `1: Active` | 2s | `on_change` | Panel in Auto/Memory mode |
| **BX123** | `mode_edit` | Bit | `1: Active` | 5s | `on_change` | Panel in Edit mode |
| **BX12C** | `machine_stopped`| Bit | `1: Stopped` | 2s | `on_change` | Axes are not moving / cycle stopped |
| **BX153** | `auto_operation` | Bit | `1: Auto Active`| 2s | `on_change` | Automatic cycle mode active |
| **BX154** | `cycle_running` | Bit | `1: Running` | 1s | `on_change` | NC G-code program is actively executing (STL) |
| **BX297** | `door_open` | Bit | `1: Open` | 2s | `on_change` | Operator splash guard door status |

---

## 5. Physical Input (X) & Output (Y) Signals
These map to physical terminal block inputs and solenoid/relay outputs (Extended Terminal Block 1 configurations).

### A. External Inputs (X)
Hexadecimal addresses from `X0000` to `X03FF` (usually checked on-change for diagnostics).

| Address | Symbol | Default Poll | Log Policy | Description |
| :--- | :--- | :--- | :--- | :--- |
| **X0006** | `PRO64` | 5s | `on_change` | Hydraulic Pump Pressure Switch 1 |
| **X000A** | `SEAT1` | 1s | `on_change` | Part Seat Detector 1 (fixture clamp check) |
| **X000B** | `SEAT2` | 1s | `on_change` | Part Seat Detector 2 |
| **X000C** | `SEAT3` | 1s | `on_change` | Part Seat Detector 3 |
| **X000D** | `SEAT4` | 1s | `on_change` | Part Seat Detector 4 |
| **X000E** | `ROBOT_MAN` | 10s | `on_change` | Robot Manual Selector Switch |
| **X000F** | `RBT_CLP` | 1s | `on_change` | Robot Clamp Signal |
| **X0010** | `RBT_UCLP` | 1s | `on_change` | Robot Unclamp Signal |
| **X001A** | `AIR_P1` | 5s | `on_change` | Main Air Pressure Switch 1 |
| **X0028** | `EXER22` | 2s | `on_change` | Door Open Request (button press) |

### B. External Outputs (Y)
Hexadecimal addresses from `Y0000` to `Y03FF`.

| Address | Symbol | Default Poll | Log Policy | Description |
| :--- | :--- | :--- | :--- | :--- |
| **Y0000** | `PUMP_ON` | 5s | `on_change` | Hydraulic Pump On solenoid |
| **Y0001** | `CLAMP_1` | 2s | `on_change` | Fixture Clamp 1 solenoid |
| **Y0002** | `UNCLP_1` | 2s | `on_change` | Fixture Unclamp 1 solenoid |
| **Y000B** | `RBT_RDY` | 2s | `on_change` | Robot Ready to Load signal |
| **Y000C** | `RBT_CLP_OK`| 2s | `on_change` | Robot Clamp Confirmation |
| **Y0012** | `RBT_DOOR` | 2s | `on_change` | Robot Door Open Confirmation relay |
| **Y0063** | `GRN_LIGHT` | 5s | `on_change` | Green Status Tower light |
| **Y0064** | `YEL_LIGHT` | 5s | `on_change` | Yellow Status Tower light |
| **Y0065** | `RED_LIGHT` | 1s | `on_change` | Red Status Tower light (alarm) |

---

## 6. G-Code Macro Variables (#)

Access Header: `MCNM`. Read/Write values that NC programs read dynamically.

| Address Range | Type | R/W | Default Poll | Log Policy | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **#100 – #199** | Local | R/W | 10s | `never` | Volatile macro common variables (Reset on power cycle) |
| **#500 – #999** | Common | R/W | 10s | `on_change` | Non-volatile common variables (Persistent) |
| **#1000 – #1031** | Interface | R | 1s | `on_change` | Interface Inputs (mapped from PLC registers 513–544) |
| **#1100 – #1131** | Interface | R/W | 1s | `on_change` | Interface Outputs (mapped to PLC registers 509–540) |
| **#5201 – #5204** | Offset | R/W | 30s | `on_change` | G54 Work Zero Offset values (X, Y, Z, 4th axis) |
| **#5221 – #5224** | Offset | R/W | 30s | `on_change` | G55 Work Zero Offset values (X, Y, Z, 4th axis) |
| **#10001 – #10099**| Offset | R/W | 30s | `on_change` | Tool Length Offsets for Tool #1 to Tool #99 |
| **#12001 – #12099**| Offset | R/W | 30s | `on_change` | Tool Wear/Diameter Offsets for Tool #1 to Tool #99 |
| **#3000** | System | W | — | `never` | Generate System Alarm (stops cycle, displays message) |
| **#3001** | Timer | R/W | 10s | `never` | System Millisecond Timer (clears to 0 on NC start) |

---

## 7. File-Based Databases (FTP / Data Bank)

For bulk configuration loading, these can be pulled from the NC's internal FTP server.

| FTP Filename | Data Name | Type | Description |
| :--- | :--- | :--- | :--- |
| `O****.NC` | `O****` | G-Code | Machining programs |
| `TOLCun.NC` | `TOLCun` | Data Bank | Tool life, length, wear offset directory |
| `WKCNTR.NC` | `W K C N T R`| Data Bank | Workpiece counter limit and current count (up to 4 parts) |
| `MAINTC.NC` | `M A I N T C`| Data Bank | Maintenance logs (Accumulated spindle time, axes travel, ATC cycles) |
| `PRD3.NC` | `P R D 3` | Data Log | Built-in CNC operation log (Power on, operating time, error events) |
| `POSSun.NC` | `POSSun` | Data Bank | Work coordinate offsets database |

---

## 8. Recommended Logging Schema (`logging_config.csv`)

To set up the dynamic logger, we will use a configuration table matching this guide:

```csv
parameter_id,cnc_command_type,address_or_param,poll_interval_s,log_policy,change_threshold,description
spindle_rpm,BDX,0098,1,on_change,10,Current Spindle RPM
spindle_load,BDX,0101,1,on_change,5,Spindle load in 0.1% torque
cycle_running,BX,0154,1,on_change,0,Program run state (STL)
alarm_active,BX,0115,1,on_change,0,CNC Alarm state
active_program,BDX,0128,5,on_change,0,Currently loaded program number
x_axis_pos,BDX,0000,2,never,0,X coordinate (dashboard display only)
y_axis_pos,BDX,0002,2,never,0,Y coordinate (dashboard display only)
z_axis_pos,BDX,0004,2,never,0,Z coordinate (dashboard display only)
parts_counter,WKCNTR,1,10,on_change,0,Workpiece 1 counter value
tool_life_used,MCNM,10001,60,on_change,1,Tool 1 length offset
```
