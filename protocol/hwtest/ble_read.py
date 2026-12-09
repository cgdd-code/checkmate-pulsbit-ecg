# BLE Stufe 3/4: Geräteinfo-Service lesen, INFO (CMD 20), optional Dateien lesen (CMD 3/4/5).
# Nur lesende Befehle, wie PulsebitBleCmd. Aufruf: ble_read.py [datei ...]
import asyncio, sys, os, json, time
from bleak import BleakScanner, BleakClient
WR, NT = "8b00ace7-eb0b-49b0-bbe9-9aee0a26e1a3", "0734594a-a8e7-4b1a-a6b1-cd5243059a57"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "work", "device_data", os.environ.get("OUTDIR", "ble"))
T = [0]*256
for x in range(256):
    c = x
    for _ in range(8): c = ((c << 1) ^ 7) & 255 if c & 128 else (c << 1) & 255
    T[x] = c
def crc8(b):
    c = 0
    for v in b: c = T[c ^ v]
    return c
def req(cmd, seq=0, payload=b""):
    f = bytearray([0xAA, cmd, (~cmd) & 0xFF, seq & 0xFF, seq >> 8, len(payload) & 0xFF, len(payload) >> 8]) + payload
    return bytes(f + bytes([crc8(f)]))
buf = bytearray(); q = None; trace = []
def on_notify(_, data):
    buf.extend(data)
    while True:
        i = buf.find(0x55)
        if i < 0: buf.clear(); return
        del buf[:i]
        if len(buf) < 7: return
        n = 8 + int.from_bytes(buf[5:7], "little")
        if len(buf) < n: return
        q.put_nowait(bytes(buf[:n])); del buf[:n]
async def xfer(c, frame, label, timeout=5):
    await c.write_gatt_char(WR, frame, response=False)
    r = await asyncio.wait_for(q.get(), timeout)
    ok = crc8(r[:-1]) == r[-1]
    trace.append(f"{label}: tx={frame.hex(' ')[:60]} rx_len={len(r)} hdr={r[:7].hex(' ')} crc_ok={ok}")
    return r
async def main():
    global q
    q = asyncio.Queue()
    dev = await BleakScanner.find_device_by_filter(lambda d, a: (a.local_name or d.name or "").split(" ")[0] == "Pulsebit", timeout=15)
    if not dev: sys.exit("Pulsebit nicht gefunden")
    async with BleakClient(dev, timeout=15) as c:
        print("verbunden, MTU", c.mtu_size)
        for u, n in [("2a29","Hersteller"),("2a24","Modell"),("2a25","SN"),("2a27","HW"),("2a26","FW"),("2a28","SW")]:
            try: print(f"  DIS {n}: {(await c.read_gatt_char(f'0000{u}-0000-1000-8000-00805f9b34fb')).decode(errors='replace')!r}")
            except Exception as e: print(f"  DIS {n}: Fehler {e}")
        try: print("  Batterie:", (await c.read_gatt_char("00002a19-0000-1000-8000-00805f9b34fb"))[0], "%")
        except Exception as e: print("  Batterie: Fehler", e)
        await c.start_notify(NT, on_notify)
        r = await xfer(c, req(20), "INFO")
        print("INFO status", r[1], "~", r[2], "seq", r[3:5].hex(), "len", int.from_bytes(r[5:7], "little"))
        try: print("INFO JSON:", json.dumps(json.loads(r[7:-1].decode()), ensure_ascii=False))
        except Exception: print("INFO payload:", r[7:-1])
        names = list(sys.argv[1:]); i = 0
        while i < len(names):
            name = names[i]; i += 1
            if not name.endswith(".dat") and os.path.exists(os.path.join(OUT, name)):
                print(f"{name}: liegt schon in {OUT}, übersprungen"); continue
            t0 = time.time()
            r = await xfer(c, req(3, 0, name.encode() + b"\0"), f"START {name}")
            if r[1] != 0: print(f"{name}: Status {r[1]:#04x} ~{r[2]:#04x}, len {int.from_bytes(r[5:7],'little')}, payload {r[7:-1].hex()} (nicht vorhanden?)"); continue
            content = r[7:-1]; size = int.from_bytes(content, "little")
            print(f"{name}: READ_START content={content.hex()} ({len(content)} B) → size {size}")
            data = bytearray(); seq = 0
            while len(data) < size:
                r = await xfer(c, req(4, seq), f"CONTENT#{seq}"); seq += 1
                data += r[7:-1]
            await xfer(c, req(5), "END")
            os.makedirs(OUT, exist_ok=True); p = os.path.abspath(os.path.join(OUT, name))
            open(p, "wb").write(data[:size])
            print(f"{name}: {len(data)} B in {seq} Blöcken, {time.time()-t0:.1f} s → {p}")
            if name.endswith("dlc.dat"):
                for k in range(0, size - 16, 17):
                    rec = data[k:k+17]; y = int.from_bytes(rec[0:2], "little")
                    rn = f"{y:04d}{rec[2]:02d}{rec[3]:02d}{rec[4]:02d}{rec[5]:02d}{rec[6]:02d}"
                    print(f"   Record {rn}  hr={int.from_bytes(rec[7:9],'little')}  raw={bytes(rec).hex(' ')}")
                    if os.environ.get("FOLLOW", "1") == "1" and rn not in names: names.append(rn)
        await c.stop_notify(NT)
    print("getrennt")
    print("\n".join(trace[:3] + (["…"] if len(trace) > 6 else []) + trace[-3:] if len(trace) > 6 else trace))
asyncio.run(main())
