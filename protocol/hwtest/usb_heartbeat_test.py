# H23-Test 2, nur lesend: mehrere Dateien in einer Sitzung + Heartbeat 0x06 in der Pause
# Ping -> 1dlc.dat -> neueste EKG-Datei -> 10 x (1 s Pause, 0x06) -> Ping -> 0x04 -> close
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
# Warten, bis das Gerät im USB-Modus ist: Ping wiederholen, bis er beantwortet wird (WAIT Sekunden, Standard 240).
import os
WAIT = float(os.environ.get("WAIT", "240")); d = None
while time.time() - t0 < WAIT:
    try:
        d = hid.device(); d.open(VID, PID)
        ok = all(d.write(b"\x00" + b"\x43" * 64) >= 0 for _ in range(10))
        r = bytearray(); ts = time.time()
        while ok and len(r) < 640 and time.time() - ts < 2:
            c = d.read(64, 500)
            if c: r += bytes(c)
        if ok and len(r) == 640:
            log(f"Gerät bereit, Ping beantwortet (hdr={bytes(r[:4]).hex(' ')})"); break
        d.close(); d = None
    except OSError:
        d = None
    time.sleep(1.5)
if d is None: sys.exit("Timeout: Gerät hat nicht geantwortet")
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
def getfile(name):
    r = xfer(frame(0x0B, name), f"0x0B {name.decode()}")
    if not r: return None
    size = int.from_bytes(r[4:8], "little"); data = b""; n = 0
    while len(data) < size:
        r = xfer(frame(0x0C, name), "0x0C") if n == 0 else xfer_quiet(frame(0x0C, name))
        n += 1
        if r is None: return None
        data += r[4:4+min(635, size-len(data))]
    log(f"{name.decode()}: {len(data)}/{size} B in {n} Chunks")
    xfer(frame(0x0D), "0x0D")
    return data
def xfer_quiet(buf):
    for i in range(0, len(buf), 64):
        if d.write(b"\x00" + buf[i:i+64]) < 0: return None
    r = bytearray(); ts = time.time()
    while len(r) < 640 and time.time() - ts < 3:
        c = d.read(64, 1000)
        if c: r += bytes(c)
    return bytes(r) if len(r) == 640 and crc8(r[:639]) == r[639] else None
try:
    lst = getfile(b"1dlc.dat")
    if lst:
        rec = lst[-17:]; y = int.from_bytes(rec[0:2], "little")
        name = f"{y:04d}{rec[2]:02d}{rec[3]:02d}{rec[4]:02d}{rec[5]:02d}{rec[6]:02d}".encode()
        getfile(name)
    for k in range(10):
        time.sleep(1)
        if xfer(frame(0x06), f"Heartbeat {k+1}") is None: break
    xfer(b"\x43" * 640, "Ping 2")
    xfer(frame(0x04), "0x04")
finally:
    d.close(); log("hid_close")
