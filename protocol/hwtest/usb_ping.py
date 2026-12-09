# Stufe 3a: genau EIN Detection-Ping wie Checkme Browser Pro (640 x 0x43, kein CRC), dann 640 B lesen.
# Nur lesend. Schreibt das Rohergebnis nach ping_response.bin.
import hid, sys, time, os
VID, PID = 0xC25A, 0x330E
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "work", "device_data", "ping_response.bin")
d = hid.device(); d.open(VID, PID)
print("geöffnet:", d.get_manufacturer_string(), "/", d.get_product_string())
frame = bytes([0x43]) * 640
for i in range(0, 640, 64):                 # 10 Output-Reports à 65 B (Report-ID 0 + 64 B)
    n = d.write(b'\x00' + frame[i:i+64])
    if n < 0: sys.exit(f"write fehlgeschlagen bei Offset {i}: {d.error()}")
resp = bytearray()
t0 = time.time()
while len(resp) < 640 and time.time() - t0 < 5:
    chunk = d.read(64, 1000)                # hid_read_timeout, 64 B
    if chunk: resp += bytes(chunk)
d.close()
os.makedirs(os.path.dirname(out), exist_ok=True); open(out, 'wb').write(resp)
print(f"{len(resp)} Bytes empfangen → {os.path.abspath(out)}")
for i in range(0, min(len(resp), 64), 16):
    print(f"{i:04x}  " + ' '.join(f'{b:02x}' for b in resp[i:i+16]))
if len(resp) >= 34:
    s = resp[4:34]
    sn = s[5:0x15].split(b'\x00')[0].decode('ascii', 'replace')
    print(f"Status[1]={resp[1]:#04x}  Byte0={resp[0]:#04x}  Byte2-3={resp[2]:#04x} {resp[3]:#04x}")
    print(f"Gerätetyp={s[0]}  SN='{sn}'  Version V{s[0x16]}.{s[0x15]}")
    tbl = [0]*256
    for x in range(256):
        c = x
        for _ in range(8): c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
        tbl[x] = c
    crc = 0
    for b in resp[:639]: crc = tbl[crc ^ b]
    print(f"CRC-8 über 0x000-0x27E = {crc:#04x}, Byte 0x27F = {resp[639]:#04x}" if len(resp) == 640 else "keine 640 B")
