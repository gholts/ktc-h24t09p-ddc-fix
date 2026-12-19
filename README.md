# KTC H24T09P DDC/CI Input Select (`VCP 0x60`) Firmware Fix

Reverse engineering and 7-byte firmware fix for the **KTC H24T09P** gaming monitor (Realtek RL6432 / DW8051 scaler), whose stock firmware ships with a broken DDC/CI `VCP 0x60` (Input Select) table that makes **HDMI1 completely unreachable over DDC/CI** and swaps/shifts the other ports.

## Hardware Identified

| Component | Details |
|---|---|
| Monitor | KTC H24T09P (`EDID: SKG 0x2402`, 2022 W45, 2× DP + 2× HDMI) |
| Scaler | Realtek **RL6432** (`ChipID 0xCE`, MCCS `model(RTK)`, `VCP 0xC8 = 9`) |
| MCU | Embedded DW8051, Keil C51 banked code (Banks 0–9, common area `0x0000..0x2B23`) |
| SPI Flash | GigaDevice **GD25D80** (`JEDEC 51 40 14`, 1 MB / 8 Mbit) |
| I2C Bus (DP AUX) | `0x30` (E-DDC), `0x37` (DDC/CI), `0x4A`/`0x4B` (Realtek ISP), `0x50` (EDID) |

## Root Cause (Disassembled from Stock Firmware)

The monitor's 4 physical inputs map to internal Realtek port IDs (confirmed in OSD menu handlers at `B4:B0FE`, `B4:B36D`, `B4:B4F6`, `B4:B67D`):

- `0x03` (`_D2`) = **DP2**
- `0x04` (`_D3`) = **DP1**
- `0x05` (`_D4`) = **HDMI2**
- `0x06` (`_D5`) = **HDMI1**

### Stock `SET VCP 0x60` (`B4:6617..668D`, flash `0x046641`–`0x04668D`)

```c
// Actual bug in KTC stock firmware:
case 0x0F: SetInputPort(0x03); break; // DP2
case 0x10: SetInputPort(0x0B); break; // BUG: 0x0B = _NO_INPUT_PORT (FindPortIndex falls back to 0 -> DP2!)
case 0x11: SetInputPort(0x04); break; // BUG: selects DP1 instead of HDMI1!
case 0x12: SetInputPort(0x05); break; // selects HDMI2
// Port 0x06 (HDMI1) is never referenced anywhere in SET VCP 0x60 or any other DDC/CI handler.
```

### Stock `GET VCP 0x60` (`B8:EF88..EFC5`, flash `0x08EF88`–`0x08EFC5`)

```c
// Stock readback reports shifted/swapped codes that don't even match SET VCP 0x60:
case 0x03 (DP2):   return 0x0F; // 15
case 0x04 (DP1):   return 0x10; // 16
case 0x05 (HDMI2): return 0x11; // 17
case 0x06 (HDMI1): return 0x12; // 18
```

## The 7-Byte Fix (Standard VESA MCCS)

No firmware checksum, CRC, or signature verification exists in boot (`0x0000 -> 0x273B -> main @ B0:FDA1`). Changing 7 immediate operand bytes fixes both `SET` and `GET VCP 0x60` to standard VESA MCCS codes:

| VCP `0x60` | Physical Port | Internal ID |
|---|---|---|
| `0x0F` (15) | **DP1** | `0x04` |
| `0x10` (16) | **DP2** | `0x03` |
| `0x11` (17) | **HDMI1** | `0x06` |
| `0x12` (18) | **HDMI2** | `0x05` |

Exact byte changes (applied by [`patch.py`](patch.py) and committed in git history on top of the stock dump in [`firmware/h24t09p.bin`](firmware/h24t09p.bin)):

| Flash Offset | Bank:Addr | Stock | Fixed | Description |
|---|---|---|---|---|
| `0x04664C` | `B4:664C` | `0x03` | `0x04` | `SET 0x0F` (DP1) → port `0x04` |
| `0x04665E` | `B4:665E` | `0x0B` | `0x03` | `SET 0x10` (DP2) → port `0x03` |
| `0x046670` | `B4:6670` | `0x04` | `0x06` | `SET 0x11` (HDMI1) → port `0x06` |
| `0x08EFA4` | `B8:EFA4` | `0x0F` | `0x10` | `GET` port `0x03` (DP2) → `0x10` |
| `0x08EFAC` | `B8:EFAC` | `0x10` | `0x0F` | `GET` port `0x04` (DP1) → `0x0F` |
| `0x08EFB4` | `B8:EFB4` | `0x11` | `0x12` | `GET` port `0x05` (HDMI2) → `0x12` |
| `0x08EFBC` | `B8:EFBC` | `0x12` | `0x11` | `GET` port `0x06` (HDMI1) → `0x11` |

## Dumping & Flashing

### 1. Dump your own stock firmware (macOS Apple Silicon, over DisplayPort cable)

```bash
swiftc -O tools/i2c.swift -o tools/i2c
./tools/i2c isp-probe
./tools/i2c isp-dump my_stock_backup.bin 1048576
```

### 2. Generate the patched firmware (and optional 4 KB sectors)

```bash
python3 patch.py my_stock_backup.bin my_patched.bin --export-sectors out_sectors/
```

### 3. Flash the patched firmware (Hardware `/WP` Note)

On the KTC H24T09P, the GD25D80 flash chip's status register is locked to `0x9C` (`SRP0 = 1`, `BP2..0 = 111`) and its hardware `/WP` pin (SOIC-8 Pin 3) is held **LOW** by scaler GPIO `0xFE19` (`Port 6.1`, set at `B4:CAE2` and only pulsed high during internal EEPROM saves at `B2:7D9E`).

Because `SRP0 = 1` + `/WP = 0` hardware-blocks `WRSR (0x01)` over the cable-only `I2C 0x4A` ISP interface (and KTC removed the OSD `DDC/CI = OFF` toggle that would otherwise expose Realtek's live `ScalerDebug` `I2C 0x35` XDATA-write interface), flashing requires pulling `/WP` (Pin 3 of the GD25D80) HIGH:

- **Option A — Direct SPI clip (recommended, zero brick risk):**
  Clip an SOIC-8 test clip (CH341A / Raspberry Pi / `flashrom`) onto the GD25D80 chip (which drives Pin 3 `/WP` to 3.3V) and flash `my_patched.bin`:
  ```bash
  flashrom -p ch341a_spi -r backup.bin
  flashrom -p ch341a_spi -w my_patched.bin
  ```
- **Option B — Cable ISP (`0x4A`) with Pin 3 (`/WP`) pulled to 3.3V:**
  While holding Pin 3 of the GD25D80 to 3.3V, flash just the two 4 KB sectors over DisplayPort:
  ```bash
  ./tools/i2c isp-flash-sector 0x046000 out_sectors/sector_046000.bin
  ./tools/i2c isp-flash-sector 0x08E000 out_sectors/sector_08E000.bin
  ```

## Repository Contents

- `firmware/h24t09p.bin` — 1 MB flash image (commit 1 = stock dump, commit 2 = patched VESA MCCS fix)
- `patch.py` — reproducible 7-byte patcher and verifier
- `tools/i2c.swift` — Apple Silicon `IOAVService` I2C/DDC/CI + Realtek ISP dumper & sector flasher
- `tools/dis8051.py` — 8051 disassembler with Keil C51 `?C?CCASE` switch-table support
