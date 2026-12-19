#!/usr/bin/env python3
import sys

# Complete 8051 opcode table: opcode -> (length, format_string)
# Format placeholders: {r8}=rel, {d8}=imm8, {dir}=direct, {bit}=bit, {a11}=ajmp/acall, {a16}=addr16
OPS = {
    0x00: (1, "NOP"),
    0x01: (2, "AJMP {a11}"), 0x02: (3, "LJMP {a16}"), 0x03: (1, "RR A"),
    0x04: (1, "INC A"), 0x05: (2, "INC {dir}"), 0x06: (1, "INC @R0"), 0x07: (1, "INC @R1"),
    0x08: (1, "INC R0"), 0x09: (1, "INC R1"), 0x0A: (1, "INC R2"), 0x0B: (1, "INC R3"),
    0x0C: (1, "INC R4"), 0x0D: (1, "INC R5"), 0x0E: (1, "INC R6"), 0x0F: (1, "INC R7"),
    0x10: (3, "JBC {bit}, {r8_2}"), 0x11: (2, "ACALL {a11}"), 0x12: (3, "LCALL {a16}"), 0x13: (1, "RRC A"),
    0x14: (1, "DEC A"), 0x15: (2, "DEC {dir}"), 0x16: (1, "DEC @R0"), 0x17: (1, "DEC @R1"),
    0x18: (1, "DEC R0"), 0x19: (1, "DEC R1"), 0x1A: (1, "DEC R2"), 0x1B: (1, "DEC R3"),
    0x1C: (1, "DEC R4"), 0x1D: (1, "DEC R5"), 0x1E: (1, "DEC R6"), 0x1F: (1, "DEC R7"),
    0x20: (3, "JB {bit}, {r8_2}"), 0x21: (2, "AJMP {a11}"), 0x22: (1, "RET"), 0x23: (1, "RL A"),
    0x24: (2, "ADD A, #{d8}"), 0x25: (2, "ADD A, {dir}"), 0x26: (1, "ADD A, @R0"), 0x27: (1, "ADD A, @R1"),
    0x28: (1, "ADD A, R0"), 0x29: (1, "ADD A, R1"), 0x2A: (1, "ADD A, R2"), 0x2B: (1, "ADD A, R3"),
    0x2C: (1, "ADD A, R4"), 0x2D: (1, "ADD A, R5"), 0x2E: (1, "ADD A, R6"), 0x2F: (1, "ADD A, R7"),
    0x30: (3, "JNB {bit}, {r8_2}"), 0x31: (2, "ACALL {a11}"), 0x32: (1, "RETI"), 0x33: (1, "RLC A"),
    0x34: (2, "ADDC A, #{d8}"), 0x35: (2, "ADDC A, {dir}"), 0x36: (1, "ADDC A, @R0"), 0x37: (1, "ADDC A, @R1"),
    0x38: (1, "ADDC A, R0"), 0x39: (1, "ADDC A, R1"), 0x3A: (1, "ADDC A, R2"), 0x3B: (1, "ADDC A, R3"),
    0x3C: (1, "ADDC A, R4"), 0x3D: (1, "ADDC A, R5"), 0x3E: (1, "ADDC A, R6"), 0x3F: (1, "ADDC A, R7"),
    0x40: (2, "JC {r8}"), 0x41: (2, "AJMP {a11}"), 0x42: (2, "ORL {dir}, A"), 0x43: (3, "ORL {dir}, #{d8_2}"),
    0x44: (2, "ORL A, #{d8}"), 0x45: (2, "ORL A, {dir}"), 0x46: (1, "ORL A, @R0"), 0x47: (1, "ORL A, @R1"),
    0x48: (1, "ORL A, R0"), 0x49: (1, "ORL A, R1"), 0x4A: (1, "ORL A, R2"), 0x4B: (1, "ORL A, R3"),
    0x4C: (1, "ORL A, R4"), 0x4D: (1, "ORL A, R5"), 0x4E: (1, "ORL A, R6"), 0x4F: (1, "ORL A, R7"),
    0x50: (2, "JNC {r8}"), 0x51: (2, "ACALL {a11}"), 0x52: (2, "ANL {dir}, A"), 0x53: (3, "ANL {dir}, #{d8_2}"),
    0x54: (2, "ANL A, #{d8}"), 0x55: (2, "ANL A, {dir}"), 0x56: (1, "ANL A, @R0"), 0x57: (1, "ANL A, @R1"),
    0x58: (1, "ANL A, R0"), 0x59: (1, "ANL A, R1"), 0x5A: (1, "ANL A, R2"), 0x5B: (1, "ANL A, R3"),
    0x5C: (1, "ANL A, R4"), 0x5D: (1, "ANL A, R5"), 0x5E: (1, "ANL A, R6"), 0x5F: (1, "ANL A, R7"),
    0x60: (2, "JZ {r8}"), 0x61: (2, "AJMP {a11}"), 0x62: (2, "XRL {dir}, A"), 0x63: (3, "XRL {dir}, #{d8_2}"),
    0x64: (2, "XRL A, #{d8}"), 0x65: (2, "XRL A, {dir}"), 0x66: (1, "XRL A, @R0"), 0x67: (1, "XRL A, @R1"),
    0x68: (1, "XRL A, R0"), 0x69: (1, "XRL A, R1"), 0x6A: (1, "XRL A, R2"), 0x6B: (1, "XRL A, R3"),
    0x6C: (1, "XRL A, R4"), 0x6D: (1, "XRL A, R5"), 0x6E: (1, "XRL A, R6"), 0x6F: (1, "XRL A, R7"),
    0x70: (2, "JNZ {r8}"), 0x71: (2, "ACALL {a11}"), 0x72: (2, "ORL C, {bit}"), 0x73: (1, "JMP @A+DPTR"),
    0x74: (2, "MOV A, #{d8}"), 0x75: (3, "MOV {dir}, #{d8_2}"), 0x76: (2, "MOV @R0, #{d8}"), 0x77: (2, "MOV @R1, #{d8}"),
    0x78: (2, "MOV R0, #{d8}"), 0x79: (2, "MOV R1, #{d8}"), 0x7A: (2, "MOV R2, #{d8}"), 0x7B: (2, "MOV R3, #{d8}"),
    0x7C: (2, "MOV R4, #{d8}"), 0x7D: (2, "MOV R5, #{d8}"), 0x7E: (2, "MOV R6, #{d8}"), 0x7F: (2, "MOV R7, #{d8}"),
    0x80: (2, "SJMP {r8}"), 0x81: (2, "AJMP {a11}"), 0x82: (2, "ANL C, {bit}"), 0x83: (1, "MOVC A, @A+PC"),
    0x84: (1, "DIV AB"), 0x85: (3, "MOV {dir2}, {dir}"), 0x86: (2, "MOV {dir}, @R0"), 0x87: (2, "MOV {dir}, @R1"),
    0x88: (2, "MOV {dir}, R0"), 0x89: (2, "MOV {dir}, R1"), 0x8A: (2, "MOV {dir}, R2"), 0x8B: (2, "MOV {dir}, R3"),
    0x8C: (2, "MOV {dir}, R4"), 0x8D: (2, "MOV {dir}, R5"), 0x8E: (2, "MOV {dir}, R6"), 0x8F: (2, "MOV {dir}, R7"),
    0x90: (3, "MOV DPTR, #{a16}"), 0x91: (2, "ACALL {a11}"), 0x92: (2, "MOV {bit}, C"), 0x93: (1, "MOVC A, @A+DPTR"),
    0x94: (2, "SUBB A, #{d8}"), 0x95: (2, "SUBB A, {dir}"), 0x96: (1, "SUBB A, @R0"), 0x97: (1, "SUBB A, @R1"),
    0x98: (1, "SUBB A, R0"), 0x99: (1, "SUBB A, R1"), 0x9A: (1, "SUBB A, R2"), 0x9B: (1, "SUBB A, R3"),
    0x9C: (1, "SUBB A, R4"), 0x9D: (1, "SUBB A, R5"), 0x9E: (1, "SUBB A, R6"), 0x9F: (1, "SUBB A, R7"),
    0xA0: (2, "ORL C, /{bit}"), 0xA1: (2, "AJMP {a11}"), 0xA2: (2, "MOV C, {bit}"), 0xA3: (1, "INC DPTR"),
    0xA4: (1, "MUL AB"), 0xA5: (1, "DB 0xA5"), 0xA6: (2, "MOV @R0, {dir}"), 0xA7: (2, "MOV @R1, {dir}"),
    0xA8: (2, "MOV R0, {dir}"), 0xA9: (2, "MOV R1, {dir}"), 0xAA: (2, "MOV R2, {dir}"), 0xAB: (2, "MOV R3, {dir}"),
    0xAC: (2, "MOV R4, {dir}"), 0xAD: (2, "MOV R5, {dir}"), 0xAE: (2, "MOV R6, {dir}"), 0xAF: (2, "MOV R7, {dir}"),
    0xB0: (2, "ANL C, /{bit}"), 0xB1: (2, "ACALL {a11}"), 0xB2: (2, "CPL {bit}"), 0xB3: (1, "CPL C"),
    0xB4: (3, "CJNE A, #{d8}, {r8_2}"), 0xB5: (3, "CJNE A, {dir}, {r8_2}"), 0xB6: (3, "CJNE @R0, #{d8}, {r8_2}"), 0xB7: (3, "CJNE @R1, #{d8}, {r8_2}"),
    0xB8: (3, "CJNE R0, #{d8}, {r8_2}"), 0xB9: (3, "CJNE R1, #{d8}, {r8_2}"), 0xBA: (3, "CJNE R2, #{d8}, {r8_2}"), 0xBB: (3, "CJNE R3, #{d8}, {r8_2}"),
    0xBC: (3, "CJNE R4, #{d8}, {r8_2}"), 0xBD: (3, "CJNE R5, #{d8}, {r8_2}"), 0xBE: (3, "CJNE R6, #{d8}, {r8_2}"), 0xBF: (3, "CJNE R7, #{d8}, {r8_2}"),
    0xC0: (2, "PUSH {dir}"), 0xC1: (2, "AJMP {a11}"), 0xC2: (2, "CLR {bit}"), 0xC3: (1, "CLR C"),
    0xC4: (1, "SWAP A"), 0xC5: (2, "XCH A, {dir}"), 0xC6: (1, "XCH A, @R0"), 0xC7: (1, "XCH A, @R1"),
    0xC8: (1, "XCH A, R0"), 0xC9: (1, "XCH A, R1"), 0xCA: (1, "XCH A, R2"), 0xCB: (1, "XCH A, R3"),
    0xCC: (1, "XCH A, R4"), 0xCD: (1, "XCH A, R5"), 0xCE: (1, "XCH A, R6"), 0xCF: (1, "XCH A, R7"),
    0xD0: (2, "POP {dir}"), 0xD1: (2, "ACALL {a11}"), 0xD2: (2, "SETB {bit}"), 0xD3: (1, "SETB C"),
    0xD4: (1, "DA A"), 0xD5: (3, "DJNZ {dir}, {r8_2}"), 0xD6: (1, "XCHD A, @R0"), 0xD7: (1, "XCHD A, @R1"),
    0xD8: (2, "DJNZ R0, {r8}"), 0xD9: (2, "DJNZ R1, {r8}"), 0xDA: (2, "DJNZ R2, {r8}"), 0xDB: (2, "DJNZ R3, {r8}"),
    0xDC: (2, "DJNZ R4, {r8}"), 0xDD: (2, "DJNZ R5, {r8}"), 0xDE: (2, "DJNZ R6, {r8}"), 0xDF: (2, "DJNZ R7, {r8}"),
    0xE0: (1, "MOVX A, @DPTR"), 0xE1: (2, "AJMP {a11}"), 0xE2: (1, "MOVX A, @R0"), 0xE3: (1, "MOVX A, @R1"),
    0xE4: (1, "CLR A"), 0xE5: (2, "MOV A, {dir}"), 0xE6: (1, "MOV A, @R0"), 0xE7: (1, "MOV A, @R1"),
    0xE8: (1, "MOV A, R0"), 0xE9: (1, "MOV A, R1"), 0xEA: (1, "MOV A, R2"), 0xEB: (1, "MOV A, R3"),
    0xEC: (1, "MOV A, R4"), 0xED: (1, "MOV A, R5"), 0xEE: (1, "MOV A, R6"), 0xEF: (1, "MOV A, R7"),
    0xF0: (1, "MOVX @DPTR, A"), 0xF1: (2, "ACALL {a11}"), 0xF2: (1, "MOVX @R0, A"), 0xF3: (1, "MOVX @R1, A"),
    0xF4: (1, "CPL A"), 0xF5: (2, "MOV {dir}, A"), 0xF6: (1, "MOV @R0, A"), 0xF7: (1, "MOV @R1, A"),
    0xF8: (1, "MOV R0, A"), 0xF9: (1, "MOV R1, A"), 0xFA: (1, "MOV R2, A"), 0xFB: (1, "MOV R3, A"),
    0xFC: (1, "MOV R4, A"), 0xFD: (1, "MOV R5, A"), 0xFE: (1, "MOV R6, A"), 0xFF: (1, "MOV R7, A"),
}

def disasm(data, bank, start, end):
    bk = data[bank*0x10000:(bank+1)*0x10000]
    pc = start
    while pc < end:
        op = bk[pc]
        length, fmt = OPS[op]
        bs = bk[pc:pc+length]
        nxt = pc + length
        def s8(x): return x - 256 if x >= 128 else x
        vals = {}
        if length >= 2:
            b1 = bs[1]
            vals["d8"] = f"0x{b1:02X}"
            vals["dir"] = f"0x{b1:02X}"
            vals["bit"] = f"0x{b1:02X}"
            vals["r8"] = f"0x{(nxt + s8(b1)) & 0xFFFF:04X}"
            vals["a11"] = f"0x{((nxt & 0xF800) | ((op & 0xE0) << 3) | b1):04X}"
        if length == 3:
            b1, b2 = bs[1], bs[2]
            vals["d8_2"] = f"0x{b2:02X}"
            vals["dir2"] = f"0x{b2:02X}"
            vals["r8_2"] = f"0x{(nxt + s8(b2)) & 0xFFFF:04X}"
            vals["a16"] = f"0x{(b1 << 8) | b2:04X}"
        text = fmt.format(**vals)
        print(f"B{bank}:{pc:04X}  {bs.hex():8s}  {text}")
        pc = nxt
        if bs == b"\x12\x1B\x1E":
            # Parse ?C?CCASE table inline!
            while pc + 3 < end:
                hi, lo = bk[pc], bk[pc+1]
                if hi == 0 and lo == 0:
                    d = (bk[pc+2] << 8) | bk[pc+3]
                    print(f"B{bank}:{pc:04X}  {bk[pc:pc+4].hex():8s}  ; default -> 0x{d:04X}")
                    pc += 4
                    break
                tgt = (hi << 8) | lo
                val = bk[pc+2]
                print(f"B{bank}:{pc:04X}  {bk[pc:pc+3].hex():8s}  ; case 0x{val:02X} ({val}) -> 0x{tgt:04X}")
                pc += 3

if __name__ == "__main__":
    fw_path = sys.argv[4] if len(sys.argv) > 4 else "firmware/h24t09p.bin"
    data = open(fw_path, "rb").read()
    bank = int(sys.argv[1])
    start = int(sys.argv[2], 16)
    end = int(sys.argv[3], 16)
    disasm(data, bank, start, end)
