# SCHREIBEND: stellt die Geräteuhr auf die lokale Zeit des Rechners, genau wie die Hersteller-App
# (PulsebitBleCmd.syncTime: CMD 22 PARA_SYNC, JSON {"SetTIME":"yyyy-MM-dd,HH:mm:ss"}, Ortszeit).
# Nur nach ausdrücklicher Freigabe ausführen. Danach wird zur Kontrolle INFO gelesen.
import asyncio, sys, json, time, datetime
from bleak import BleakScanner, BleakClient
WR, NT = "8b00ace7-eb0b-49b0-bbe9-9aee0a26e1a3", "0734594a-a8e7-4b1a-a6b1-cd5243059a57"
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
async def main():
    q = asyncio.Queue(); buf = bytearray()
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
    dev = await BleakScanner.find_device_by_filter(lambda d, a: (a.local_name or d.name or "").split(" ")[0] == "Pulsebit", timeout=15)
    if not dev: sys.exit("Pulsebit nicht gefunden (BT-Modus am Gerät an?)")
    async with BleakClient(dev, timeout=15) as c:
        await c.start_notify(NT, on_notify)
        # auf Sekundenwechsel warten, damit die gesendete Zeit möglichst genau ist
        t = time.time(); await asyncio.sleep(1 - (t % 1))
        now = datetime.datetime.now()
        payload = json.dumps({"SetTIME": now.strftime("%Y-%m-%d,%H:%M:%S")}, separators=(",", ":")).encode()
        f = req(22, 0, payload)
        await c.write_gatt_char(WR, f, response=False)
        r = await asyncio.wait_for(q.get(), 5)
        print("gesendet:", payload.decode(), "| Frame:", f.hex(" "))
        print("Antwort :", r.hex(" "), "| status", r[1], "crc_ok", crc8(r[:-1]) == r[-1], "| payload", r[7:-1])
        await c.stop_notify(NT)
asyncio.run(main())
