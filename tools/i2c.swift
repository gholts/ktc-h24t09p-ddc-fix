import Foundation
import IOKit

// Raw Apple Silicon I2C / DDC/CI / Realtek RTD ISP utility using private IOAVService APIs.
// Compile: swiftc -O tools/i2c.swift -o tools/i2c

@_silgen_name("IOAVServiceCreateWithService")
func IOAVServiceCreateWithService(_ a: CFAllocator?, _ s: io_service_t) -> Unmanaged<CFTypeRef>?
@_silgen_name("IOAVServiceReadI2C")
func IOAVServiceReadI2C(_ s: CFTypeRef, _ chip: UInt32, _ off: UInt32, _ buf: UnsafeMutableRawPointer, _ n: UInt32) -> IOReturn
@_silgen_name("IOAVServiceWriteI2C")
func IOAVServiceWriteI2C(_ s: CFTypeRef, _ chip: UInt32, _ off: UInt32, _ buf: UnsafeMutableRawPointer, _ n: UInt32) -> IOReturn

func externalAVServices() -> [CFTypeRef] {
    var out: [CFTypeRef] = []
    var it: io_iterator_t = 0
    IOServiceGetMatchingServices(kIOMainPortDefault, IOServiceMatching("DCPAVServiceProxy"), &it)
    while case let s = IOIteratorNext(it), s != 0 {
        let loc = IORegistryEntryCreateCFProperty(s, "Location" as CFString, kCFAllocatorDefault, 0)?.takeRetainedValue() as? String
        if loc == "External", let av = IOAVServiceCreateWithService(kCFAllocatorDefault, s)?.takeRetainedValue() {
            out.append(av)
        }
    }
    return out
}

func hex(_ b: [UInt8]) -> String { b.map { String(format: "%02X", $0) }.joined(separator: " ") }

func parseHex(_ s: String) -> UInt32 {
    let cleaned = s.hasPrefix("0x") || s.hasPrefix("0X") ? String(s.dropFirst(2)) : s
    guard let v = UInt32(cleaned, radix: 16) else {
        fputs("Invalid hex value: \(s)\n", stderr)
        exit(1)
    }
    return v
}

let args = CommandLine.arguments
guard let av = externalAVServices().first else {
    fputs("Error: no external DCPAVServiceProxy display found.\n", stderr)
    exit(1)
}

func rreg(_ chip: UInt32, _ reg: UInt32) -> (IOReturn, UInt8) {
    var b: UInt8 = 0
    let r = IOAVServiceReadI2C(av, chip, reg, &b, 1)
    return (r, b)
}

func wreg(_ chip: UInt32, _ reg: UInt32, _ val: UInt8) -> IOReturn {
    var b: UInt8 = val
    return IOAVServiceWriteI2C(av, chip, reg, &b, 1)
}

func waitCC() {
    for _ in 0..<200 {
        if (rreg(0x4A, 0x60).1 & 1) == 0 { return }
        usleep(1000)
    }
}

func spiRDSR() -> UInt8 {
    _ = wreg(0x4A, 0x60, 0x42)
    _ = wreg(0x4A, 0x61, 0x05)
    _ = wreg(0x4A, 0x60, 0x43)
    waitCC()
    return rreg(0x4A, 0x67).1
}

func waitWIP() {
    for _ in 0..<500 {
        if (spiRDSR() & 1) == 0 { return }
        usleep(2000)
    }
}

func spiWRSR(_ val: UInt8) {
    _ = wreg(0x4A, 0x62, 0x06) // WREN
    _ = wreg(0x4A, 0x60, 0x68) // cmd_type=3 (write after WREN), write_len=1, read_len=0
    _ = wreg(0x4A, 0x61, 0x01) // WRSR
    _ = wreg(0x4A, 0x64, val)
    _ = wreg(0x4A, 0x60, 0x69) // execute
    waitCC()
    waitWIP()
}

func spiReadJedec() -> [UInt8] {
    _ = wreg(0x4A, 0x60, 0x46) // cmd_type=2 (read), write_len=0, read_len=3
    _ = wreg(0x4A, 0x61, 0x9F) // RDID
    _ = wreg(0x4A, 0x60, 0x47) // execute
    waitCC()
    return [rreg(0x4A, 0x67).1, rreg(0x4A, 0x68).1, rreg(0x4A, 0x69).1]
}

func spiCCRead3(_ addr: Int) -> [UInt8] {
    _ = wreg(0x4A, 0x60, 0x5E) // cmd_type=2 (read), write_len=3, read_len=3
    _ = wreg(0x4A, 0x61, 0x03) // READ
    _ = wreg(0x4A, 0x64, UInt8((addr >> 16) & 0xFF))
    _ = wreg(0x4A, 0x65, UInt8((addr >> 8) & 0xFF))
    _ = wreg(0x4A, 0x66, UInt8(addr & 0xFF))
    _ = wreg(0x4A, 0x60, 0x5F) // execute
    waitCC()
    return [rreg(0x4A, 0x67).1, rreg(0x4A, 0x68).1, rreg(0x4A, 0x69).1]
}

func spiEraseSector4K(_ addr: Int) {
    _ = wreg(0x4A, 0x62, 0x06) // WREN
    _ = wreg(0x4A, 0x60, 0x78) // cmd_type=3 (write after WREN), write_len=3, read_len=0
    _ = wreg(0x4A, 0x61, 0x20) // 4KB Sector Erase
    _ = wreg(0x4A, 0x64, UInt8((addr >> 16) & 0xFF))
    _ = wreg(0x4A, 0x65, UInt8((addr >> 8) & 0xFF))
    _ = wreg(0x4A, 0x66, UInt8(addr & 0xFF))
    _ = wreg(0x4A, 0x60, 0x79) // execute
    waitCC()
    waitWIP()
}

func spiProgPage(_ addr: Int, _ data: [UInt8]) -> IOReturn {
    _ = wreg(0x4A, 0x62, 0x06) // WREN
    _ = wreg(0x4A, 0x6D, 0x02) // Page Program opcode
    _ = wreg(0x4A, 0x6E, 0x05) // RDSR opcode
    _ = wreg(0x4A, 0x64, UInt8((addr >> 16) & 0xFF))
    _ = wreg(0x4A, 0x65, UInt8((addr >> 8) & 0xFF))
    _ = wreg(0x4A, 0x66, UInt8(addr & 0xFF))
    _ = wreg(0x4A, 0x71, UInt8(data.count - 1))
    var copy = data
    let wr = IOAVServiceWriteI2C(av, 0x4A, 0x70, &copy, UInt32(copy.count))
    if wr != 0 { return wr }
    _ = wreg(0x4A, 0x6F, 0xA0) // ISP_EN | PROG_START
    for _ in 0..<500 {
        if (rreg(0x4A, 0x6F).1 & 0x20) == 0 { break }
        usleep(1000)
    }
    waitWIP()
    return 0
}

func exitISP() {
    _ = wreg(0x4A, 0x6F, 0x00)
    usleep(50000)
}

switch args.count > 1 ? args[1] : "" {
case "scan":
    for addr in UInt32(0x03)...UInt32(0x77) {
        var b: UInt8 = 0
        if IOAVServiceReadI2C(av, addr, 0, &b, 1) == 0 {
            print(String(format: "ACK 0x%02X  byte=%02X", addr, b))
        }
    }

case "caps":
    var offset: UInt16 = 0
    var full: [UInt8] = []
    for _ in 0..<64 {
        let p: [UInt8] = [0xF3, UInt8(offset >> 8), UInt8(offset & 0xFF)]
        var pkt: [UInt8] = [0x80 | UInt8(p.count)] + p
        var c: UInt8 = 0x6E ^ 0x51
        for x in pkt { c ^= x }
        pkt.append(c)
        if IOAVServiceWriteI2C(av, 0x37, 0x51, &pkt, UInt32(pkt.count)) != 0 { break }
        usleep(60000)
        var b = [UInt8](repeating: 0, count: 40)
        if IOAVServiceReadI2C(av, 0x37, 0x51, &b, 40) != 0 { break }
        if b[0] != 0x6E { break }
        let len = Int(b[1] & 0x7F)
        if len <= 3 || b[2] != 0xE3 { break }
        let chunk = Array(b[5..<(2 + len)])
        if chunk.isEmpty { break }
        full.append(contentsOf: chunk)
        offset += UInt16(chunk.count)
    }
    print(String(bytes: full, encoding: .ascii) ?? hex(full))

case "ddc": // ddc <payload bytes...> [-r len] [-d delay_ms]
    var rest = Array(args[2...])
    var rlen = 0
    var delayMs = 60
    if let i = rest.firstIndex(of: "-r") { rlen = Int(rest[i+1])!; rest.removeSubrange(i...i+1) }
    if let i = rest.firstIndex(of: "-d") { delayMs = Int(rest[i+1])!; rest.removeSubrange(i...i+1) }
    let p = rest.map { UInt8(parseHex($0)) }
    var pkt: [UInt8] = [0x80 | UInt8(p.count)] + p
    var c: UInt8 = 0x6E ^ 0x51
    for x in pkt { c ^= x }
    pkt.append(c)
    let w = IOAVServiceWriteI2C(av, 0x37, 0x51, &pkt, UInt32(pkt.count))
    print(String(format: "w=0x%08X ", w) + hex(pkt))
    if rlen > 0 {
        usleep(useconds_t(delayMs * 1000))
        var b = [UInt8](repeating: 0, count: rlen)
        let r = IOAVServiceReadI2C(av, 0x37, 0x51, &b, UInt32(rlen))
        print(String(format: "r=0x%08X ", r) + hex(b))
    }

case "isp-probe":
    _ = wreg(0x4A, 0x6F, 0x80)
    usleep(50000)
    guard (rreg(0x4A, 0x6F).1 & 0x80) != 0 else {
        fputs("Failed to enter Realtek ISP mode on 0x4A.\n", stderr)
        exitISP()
        exit(1)
    }
    let jedec = spiReadJedec()
    let sr = spiRDSR()
    let f3 = rreg(0x4A, 0xF3).1
    _ = wreg(0x4A, 0xF3, f3 | 0x20)
    _ = wreg(0x4A, 0xF4, 0x9F); _ = wreg(0x4A, 0xF5, 0x00)
    _ = wreg(0x4A, 0xF4, 0x00); let cid0 = rreg(0x4A, 0xF5).1
    _ = wreg(0x4A, 0xF4, 0x01); let cid1 = rreg(0x4A, 0xF5).1
    print(String(format: "Scaler ChipID: %02X %02X", cid0, cid1))
    print("SPI JEDEC ID:  " + hex(jedec))
    print(String(format: "SPI RDSR:      0x%02X (SRP0=%d BP=%d)", sr, (sr >> 7) & 1, (sr >> 2) & 7))
    print("Flash[0..2]:   " + hex(spiCCRead3(0)))
    exitISP()

case "isp-dump": // isp-dump <outfile> [size_bytes=1048576]
    let outPath = args[2]
    let totalSize = args.count > 3 ? Int(args[3])! : 1048576
    let chunkSize = 4096
    _ = wreg(0x4A, 0x6F, 0x80)
    usleep(50000)
    guard (rreg(0x4A, 0x6F).1 & 0x80) != 0 else {
        fputs("Failed to enter ISP mode.\n", stderr)
        exitISP()
        exit(1)
    }
    let first3 = spiCCRead3(0)
    _ = wreg(0x4A, 0x64, 0x00)
    _ = wreg(0x4A, 0x65, 0x00)
    _ = wreg(0x4A, 0x66, 0x00)
    var out = [UInt8]()
    out.reserveCapacity(totalSize)
    var buf = [UInt8](repeating: 0, count: chunkSize)
    let t0 = Date()
    var addr = 0
    while addr < totalSize {
        let n = min(chunkSize, totalSize - addr)
        let r = IOAVServiceReadI2C(av, 0x4A, 0x70, &buf, UInt32(n))
        if r != 0 {
            fputs(String(format: "Read failed at 0x%06X ret=0x%08X\n", addr, r), stderr)
            exitISP()
            exit(1)
        }
        out.append(contentsOf: buf[0..<n])
        addr += n
        if addr % 131072 == 0 || addr == totalSize {
            let dt = Date().timeIntervalSince(t0)
            fputs(String(format: "Dumped %d / %d bytes (%.1f%%) in %.1fs\n", addr, totalSize, Double(addr)*100.0/Double(totalSize), dt), stderr)
        }
    }
    // Byte 0 of the first 0x70 read is a stale prefetch byte; replace with exact CommonCommand read.
    out[0] = first3[0]
    var allOk = true
    for check in [0, 0x100, 0x10000, 0x40000, 0x80000, 0xC0000] where check + 3 <= totalSize {
        let ref = spiCCRead3(check)
        let got = Array(out[check..<(check+3)])
        let match = (ref == got)
        if !match { allOk = false }
        print(String(format: "Verify @0x%06X: ref=%@ got=%@ %@", check, hex(ref), hex(got), match ? "OK" : "MISMATCH"))
    }
    exitISP()
    guard allOk else { fputs("Verification FAILED!\n", stderr); exit(1) }
    try! Data(out).write(to: URL(fileURLWithPath: outPath))
    print("Saved \(out.count) bytes to \(outPath)")

case "isp-flash-sector": // isp-flash-sector <hex_sector_addr> <4096_byte_file>
    // Requires flash hardware /WP (Pin 3 on GD25D80) to be pulled HIGH so WRSR(0x00) can clear SRP0/BP bits.
    let sectorAddr = Int(parseHex(args[2]))
    guard sectorAddr % 4096 == 0 else { fputs("Address must be 4KB aligned.\n", stderr); exit(1) }
    let fileData = Array(try! Data(contentsOf: URL(fileURLWithPath: args[3])))
    guard fileData.count == 4096 else { fputs("Sector file must be exactly 4096 bytes.\n", stderr); exit(1) }
    _ = wreg(0x4A, 0x6F, 0x80)
    usleep(50000)
    guard (rreg(0x4A, 0x6F).1 & 0x80) != 0 else { fputs("ISP enter failed.\n", stderr); exitISP(); exit(1) }
    let jedec = spiReadJedec()
    guard jedec == [0x51, 0x40, 0x14] else {
        fputs("Unexpected JEDEC ID: \(hex(jedec)) (expected 51 40 14).\n", stderr)
        exitISP()
        exit(1)
    }
    spiWRSR(0x00)
    let sr = spiRDSR()
    guard sr == 0x00 else {
        fputs(String(format: "Flash unlock failed (RDSR=0x%02X). Hardware /WP pin must be pulled HIGH.\n", sr), stderr)
        exitISP()
        exit(1)
    }
    print(String(format: "Erasing 4KB sector 0x%06X...", sectorAddr))
    spiEraseSector4K(sectorAddr)
    for page in 0..<16 {
        let off = page * 256
        let slice = Array(fileData[off..<(off+256)])
        if slice.allSatisfy({ $0 == 0xFF }) { continue }
        let pr = spiProgPage(sectorAddr + off, slice)
        if pr != 0 {
            fputs(String(format: "Page program failed at 0x%06X ret=0x%08X\n", sectorAddr + off, pr), stderr)
            spiWRSR(0x9C)
            exitISP()
            exit(1)
        }
    }
    let first = spiCCRead3(sectorAddr)[0]
    _ = wreg(0x4A, 0x64, UInt8((sectorAddr >> 16) & 0xFF))
    _ = wreg(0x4A, 0x65, UInt8((sectorAddr >> 8) & 0xFF))
    _ = wreg(0x4A, 0x66, UInt8(sectorAddr & 0xFF))
    var verifyBuf = [UInt8](repeating: 0, count: 4096)
    let vr = IOAVServiceReadI2C(av, 0x4A, 0x70, &verifyBuf, 4096)
    spiWRSR(0x9C)
    exitISP()
    guard vr == 0 else { fputs("Verify read failed.\n", stderr); exit(1) }
    verifyBuf[0] = first
    if verifyBuf == fileData {
        print(String(format: "Sector 0x%06X flashed and 100%% verified (4096/4096 bytes match).", sectorAddr))
    } else {
        let diffs = zip(verifyBuf, fileData).enumerated().filter { $0.element.0 != $0.element.1 }
        fputs(String(format: "VERIFY FAILED on 0x%06X (%d mismatches, first at +0x%03X).\n", sectorAddr, diffs.count, diffs.first!.offset), stderr)
        exit(1)
    }

default:
    print("""
    Usage: i2c <command> [args...]
      scan                                   Scan external display I2C bus (0x03..0x77)
      caps                                   Read DDC/CI capabilities string (0x37)
      ddc <hex bytes...> [-r len] [-d ms]    Send raw DDC/CI packet to 0x37
      isp-probe                              Read Realtek ChipID, SPI JEDEC ID, and RDSR via 0x4A
      isp-dump <out.bin> [size=1048576]      Dump SPI flash read-only over 0x4A and verify
      isp-flash-sector <hex_addr> <4k.bin>   Flash and verify one 4KB sector (requires /WP HIGH)
    """)
}
