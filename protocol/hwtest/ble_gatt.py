# BLE Stufe 2: verbinden, GATT-Dienste auflisten, trennen. Nichts schreiben, keine Notifications.
import asyncio, sys
from bleak import BleakScanner, BleakClient
async def main():
    dev = await BleakScanner.find_device_by_filter(lambda d, a: (a.local_name or d.name or "").split(" ")[0] == "Pulsebit", timeout=15)
    if not dev: sys.exit("Pulsebit nicht gefunden")
    print("Gerät:", dev.name, dev.address)
    async with BleakClient(dev, timeout=15) as c:
        print("verbunden:", c.is_connected, " MTU:", c.mtu_size)
        for s in c.services:
            print(f"Service {s.uuid}  ({s.description})")
            for ch in s.characteristics:
                print(f"   Char {ch.uuid}  props={ch.properties}  ({ch.description})")
                for d in ch.descriptors: print(f"      Desc {d.uuid} handle={d.handle}")
    print("getrennt")
asyncio.run(main())
