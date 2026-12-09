# BLE Stufe 1: nur Advertising empfangen (kein Connect, nichts senden). 15 s.
import asyncio
from bleak import BleakScanner
SVC = "14839ac4-7d7e-415c-9a42-167340cf2339"
async def main():
    found = await BleakScanner.discover(timeout=15, return_adv=True)
    rows = sorted(found.values(), key=lambda t: -(t[1].rssi or -999))
    for dev, adv in rows:
        name = adv.local_name or dev.name or ""
        hit = any(k in name.lower() for k in ("pulsebit", "checkme")) or SVC in [u.lower() for u in adv.service_uuids]
        if hit or name:
            print(f"{'>>' if hit else '  '} {dev.address}  rssi={adv.rssi:4}  name={name!r}  services={adv.service_uuids}  mfr={ {k: v.hex() for k, v in adv.manufacturer_data.items()} }")
asyncio.run(main())
