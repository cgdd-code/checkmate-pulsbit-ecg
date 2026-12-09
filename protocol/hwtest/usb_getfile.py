# Stufe 3b: eine Datei lesen wie Checkme Browser Pro (fcn.00462d10):
#   Ping (640x0x43) -> 0x0B Größe -> 0x0C Daten (Wiederholung, je <=635 B ab +4) -> 0x0D schließen -> 0x04 Session schließen
# Nur lesende Befehle. Aufruf: getfile.py <dateiname>
import hid, sys, os, time
VID, PID = 0xC25A, 0x330E
name = sys.argv[1].encode('ascii'); assert len(name) < 20
outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "work", "device_data", "usb")
T = [0]*256
for x in range(256):
    c = x
    for _ in range(8): c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    T[x] = c
def crc8(b):
    c = 0
    for v in b: c = T[c ^ v]
    return c
def frame(cmd, fname=b''):
    f = bytearray(1152); f[0] = 0xAC; f[1] = cmd
    f[0x0F:0x0F+len(fname)] = fname
    f[0x47F] = crc8(f[:0x47F]); return bytes(f)
d = hid.device(); d.open(VID, PID)
def send(buf):
    for i in range(0, len(buf), 64):
        if d.write(b'\x00' + buf[i:i+64]) < 0: raise IOError(f"write-Fehler bei Offset {i}: {d.error()}")
def recv(timeout=3.0):
    r = bytearray(); t0 = time.time()
    while len(r) < 640 and time.time() - t0 < timeout:
        c = d.read(64, 1000)
        if c: r += bytes(c)
    return bytes(r)
log = []
def xfer(buf, label):
    send(buf); r = recv()
    ok = len(r) == 640 and crc8(r[:639]) == r[639]
    log.append(f"{label}: {len(r)} B, hdr={r[:4].hex(' ')}, crc_ok={ok}")
    return r
try:
    r = xfer(bytes([0x43])*640, "Ping")
    r = xfer(frame(0x0B, name), "0x0B")
    if len(r) < 8 or r[1] != 0:
        print(f"0x0B Status {r[1] if len(r)>1 else '?'}: Datei nicht vorhanden / Fehler"); size = None
    else:
        size = int.from_bytes(r[4:8], 'little'); print(f"Größe {name.decode()}: {size} B")
        data = bytearray(); n = 0
        while size is not None and len(data) < size:
            r = xfer(frame(0x0C, name), f"0x0C#{n}"); n += 1
            if len(r) != 640: print("0x0C: Antwort unvollständig, Abbruch"); break
            data += r[4:4+min(size-len(data), 635)]
        os.makedirs(outdir, exist_ok=True)
        p = os.path.abspath(os.path.join(outdir, name.decode()))
        open(p, 'wb').write(data); print(f"{len(data)} B gespeichert -> {p}")
    xfer(frame(0x0D), "0x0D")
except IOError as e:
    log.append(f"ABBRUCH: {e}")
finally:
    try: xfer(frame(0x04), "0x04")
    except IOError as e: log.append(f"0x04 nicht gesendet: {e}")
    finally: d.close()
print("\n".join(log[:4] + (["…"] if len(log) > 6 else []) + log[-2:] if len(log) > 6 else log))
