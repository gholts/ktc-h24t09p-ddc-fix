#!/usr/bin/env python3
"""
Patch KTC H24T09P (Realtek RL6432 / DW8051) firmware to fix broken DDC/CI VCP 0x60
(Input Select) mapping to standard VESA MCCS values.

Stock firmware bug:
  - GET VCP 0x60 (Bank 8 @ 0x08EF88):
      port 0x03 (DP2)   -> 0x0F (15)
      port 0x04 (DP1)   -> 0x10 (16)
      port 0x05 (HDMI2) -> 0x11 (17)
      port 0x06 (HDMI1) -> 0x12 (18)
  - SET VCP 0x60 (Bank 4 @ 0x046617):
      0x0F (15) -> port 0x03 (DP2)
      0x10 (16) -> port 0x0B (_NO_INPUT_PORT -> FindPortIndex fallback 0 -> DP2!)
      0x11 (17) -> port 0x04 (DP1)
      0x12 (18) -> port 0x05 (HDMI2)
      (port 0x06 / HDMI1 is completely unreachable over DDC/CI!)

Patched mapping (standard VESA MCCS for both SET and GET):
      0x0F (15) <-> port 0x04 (DP1)
      0x10 (16) <-> port 0x03 (DP2)
      0x11 (17) <-> port 0x06 (HDMI1)
      0x12 (18) <-> port 0x05 (HDMI2)
"""

import argparse
import hashlib
import pathlib
import sys

PATCHES = [
    # (flash_offset, orig_byte, new_byte, description)
    # Bank 4: SET VCP 0x60 (B4:6617..668D)
    (0x04664C, 0x03, 0x04, "SET 0x0F (DP1):   port 0x03 (DP2)   -> 0x04 (DP1)"),
    (0x04665E, 0x0B, 0x03, "SET 0x10 (DP2):   port 0x0B (NONE)  -> 0x03 (DP2)"),
    (0x046670, 0x04, 0x06, "SET 0x11 (HDMI1): port 0x04 (DP1)   -> 0x06 (HDMI1)"),
    # Note: 0x046685 is already 0x05 for SET 0x12 (HDMI2) -> port 0x05 (HDMI2)
    # Bank 8: GET VCP 0x60 (B8:EF88..EFC5)
    (0x08EFA4, 0x0F, 0x10, "GET port 0x03 (DP2):   0x0F -> 0x10 (DP2)"),
    (0x08EFAC, 0x10, 0x0F, "GET port 0x04 (DP1):   0x10 -> 0x0F (DP1)"),
    (0x08EFB4, 0x11, 0x12, "GET port 0x05 (HDMI2): 0x11 -> 0x12 (HDMI2)"),
    (0x08EFBC, 0x12, 0x11, "GET port 0x06 (HDMI1): 0x12 -> 0x11 (HDMI1)"),
]

EXPECTED_IMMUTABLE = [
    (0x046645, bytes([0xB4, 0x0F, 0x07]), "CJNE A, #0x0F"),
    (0x046653, bytes([0xB4, 0x10, 0x0B]), "CJNE A, #0x10"),
    (0x046665, bytes([0xB4, 0x11, 0x0B]), "CJNE A, #0x11"),
    (0x046677, bytes([0x64, 0x12, 0x60]), "XRL A, #0x12; JZ"),
    (0x046684, bytes([0x7F, 0x05]),       "MOV R7, #0x05 (HDMI2)"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="Patch KTC H24T09P firmware VCP 0x60 input select bug")
    ap.add_argument("input", type=pathlib.Path, help="Original 1MB stock firmware .bin")
    ap.add_argument("output", type=pathlib.Path, help="Output patched 1MB firmware .bin")
    ap.add_argument("--export-sectors", type=pathlib.Path, default=None,
                    help="Optional directory to also write patched 4KB sector binaries (sector_046000.bin, sector_08E000.bin)")
    args = ap.parse_args()

    raw = args.input.read_bytes()
    if len(raw) != 1048576:
        sys.exit(f"Error: expected 1,048,576-byte (1MB) image, got {len(raw)} bytes.")

    for off, expected, label in EXPECTED_IMMUTABLE:
        if raw[off:off + len(expected)] != expected:
            sys.exit(f"Error: signature mismatch at 0x{off:06X} ({label}). Different firmware revision?")

    patched = bytearray(raw)
    for off, old, new, desc in PATCHES:
        if raw[off] != old:
            sys.exit(f"Error: byte mismatch at 0x{off:06X}: expected 0x{old:02X}, got 0x{raw[off]:02X}")
        patched[off] = new
        print(f"  0x{off:06X}: 0x{old:02X} -> 0x{new:02X}   {desc}")

    args.output.write_bytes(patched)
    print(f"\nInput  SHA-256: {hashlib.sha256(raw).hexdigest()}")
    print(f"Output SHA-256: {hashlib.sha256(patched).hexdigest()}")
    print(f"Wrote {len(patched)} bytes to {args.output} ({len(PATCHES)} bytes modified).")

    if args.export_sectors is not None:
        args.export_sectors.mkdir(parents=True, exist_ok=True)
        for base in (0x046000, 0x08E000):
            p = args.export_sectors / f"sector_{base:06X}.bin"
            p.write_bytes(patched[base:base + 4096])
            print(f"Exported 4KB sector: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
