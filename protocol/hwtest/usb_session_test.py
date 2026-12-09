# H23-Test, nur lesend: Wie lange bleibt eine USB-Sitzung offen?
# Ping -> 10 s Pause -> 1dlc.dat lesen (0x0B/0x0C/0x0D) -> 5 s Pause -> zweiter Ping -> 0x04 -> close
import hid, time, sys
VID, PID = 0xC25A, 0x330E
T = [0]*256
for x in range(256):
    c = x
    for _ in range(8): c = ((c << 1) ^ 7) & 255 if c & 128 else (c << 1) & 255
    T[x] = c
def crc8(b):
    c = 0
    for v in b: c = T[c ^ v]
    return c
def frame(cmd, name=b""):
    f = bytearray(1152); f[0] = 0xAC; f[1] = cmd; f[0x0F:0x0F+len(name)] = name; f[0x47F] = crc8(f[:0x47F]); return bytes(f)
t0 = time.time()
def log(m): print(f"[{time.time()-t0:5.1f} s] {m}", flush=True)
d = hid.device(); d.open(VID, PID)
def xfer(buf, label):
    for i in range(0, len(buf), 64):
        if d.write(b"\x00" + buf[i:i+64]) < 0:
            log(f"{label}: WRITE-FEHLER bei Offset {i}: {d.error()}"); return None
    r = bytearray(); ts = time.time()
    while len(r) < 640 and time.time() - ts < 3:
        c = d.read(64, 1000)
        if c: r += bytes(c)
    ok = len(r) == 640 and crc8(r[:639]) == r[639]
    log(f"{label}: {len(r)} B, hdr={bytes(r[:4]).hex(' ')}, crc_ok={ok}")
    return bytes(r) if ok else None
try:
    if xfer(b"\x43" * 640, "Ping 1") is None: sys.exit(1)
    log("Pause 10 s …"); time.sleep(10)
    r = xfer(frame(0x0B, b"1dlc.dat"), "0x0B 1dlc.dat")
    if r:
        size = int.from_bytes(r[4:8], "little"); data = b""
        while len(data) < size:
            r = xfer(frame(0x0C, b"1dlc.dat"), "0x0C")
            if r is None: break
            data += r[4:4+min(635, size-len(data))]
        log(f"1dlc.dat: {len(data)}/{size} B, {len(data)//17} Records")
        xfer(frame(0x0D), "0x0D")
    log("Pause 5 s …"); time.sleep(5)
    xfer(b"\x43" * 640, "Ping 2")
    xfer(frame(0x04), "0x04")
finally:
    d.close(); log("hid_close")
