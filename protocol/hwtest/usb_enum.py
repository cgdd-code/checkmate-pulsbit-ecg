# Stufe 1: nur auflisten, kein open(), kein write()
import hid
found = False
for d in hid.enumerate():
    if d['vendor_id'] == 0xC25A or 'checkme' in (d.get('product_string') or '').lower():
        found = True
        for k in ('vendor_id','product_id','manufacturer_string','product_string','serial_number',
                  'release_number','usage_page','usage','interface_number','path'):
            v = d.get(k)
            print(f"{k:20} {hex(v) if isinstance(v,int) and k!='interface_number' else v}")
        print('-'*40)
if not found:
    print("Kein Gerät mit VID 0xC25A gefunden. Alle HID-Geräte:")
    for d in hid.enumerate():
        print(hex(d['vendor_id']), hex(d['product_id']), d.get('product_string'))
