# Hardware-Testskripte (Zielgerät Checkme Plus, Typ 53)

Mit diesen Skripten liefen die Tests in `protocol/05` §6–§12. Bis auf `ble_settime.py` senden sie **nur lesende Befehle**
(USB: Ping, 0x0B/0x0C/0x0D, 0x04; BLE: INFO, READ_START/CONTENT/END, GATT-Reads), nie Schreib-, Lösch- oder Firmware-Befehle.

Ausgaben landen in `work/device_data/` (gitignored). Das sind Gesundheitsdaten: **nie committen.**

## Einrichtung

Die Skripte nutzen dieselbe Umgebung wie das Programm (`hidapi`, `bleak`), siehe `docs/ANLEITUNG.md`:

```bash
uv sync                       # im Repository-Wurzelverzeichnis
uv run python -I protocol/hwtest/usb_enum.py
```

Beim ersten BLE-Zugriff fragt macOS nach der Bluetooth-Freigabe für das Terminal. Solange sie fehlt, meldet bleak „Bluetooth device is turned off“.

Unter Windows mit `-X utf8` aufrufen (`uv run python -I -X utf8 protocol/hwtest/…`). Wegen `-I` greift `PYTHONUTF8` nicht,
und die Konsole (cp1252) bricht sonst bei Zeichen wie „→“ ab. Das Gerät erscheint unter Windows erst im USB-Modus als HID-Gerät.
Windows verbindet per BLE ohne Kopplung (`protocol/05` §13).

## Skripte

| Skript | Zweck | Aufruf |
|---|---|---|
| `usb_enum.py` | HID-Geräte nur auflisten (kein open) | `uv run python -I protocol/hwtest/usb_enum.py` |
| `usb_ping.py` | ein Ping, Antwort zerlegen | `… usb_ping.py` |
| `usb_getfile.py` | eine Datei per USB lesen (Ping → 0x0B → 0x0C… → 0x0D → 0x04) | `… usb_getfile.py 1dlc.dat` |
| `usb_session_test.py` | H23-Test: Ping, 10 s Pause, Datei, 5 s Pause, Ping, 0x04 | `… usb_session_test.py` |
| `usb_heartbeat_test.py` | wartet auf einen beantworteten Ping (bis 240 s), dann Liste + neueste EKG-Datei, 10 × Heartbeat, Ping, 0x04 | `… usb_heartbeat_test.py` |
| `ble_scan.py` | 15 s Werbung empfangen (kein Connect) | `… ble_scan.py` |
| `ble_gatt.py` | verbinden, GATT auflisten, trennen | `… ble_gatt.py` |
| `ble_read.py` | INFO + Dateien lesen; bei `*dlc.dat` werden alle Aufnahmen nachgeladen (`FOLLOW=0` schaltet das ab, `OUTDIR=name` wählt den Unterordner) | `… ble_read.py 1dlc.dat usr.dat` |
| `ble_settime.py` | **SCHREIBEND:** Geräteuhr auf die PC-Ortszeit stellen (wie die Hersteller-App). Nur mit Freigabe | `… ble_settime.py` |
| `decode_pulsebit.py` | Wellenformdatei (44-B-Header) dekodieren, CSV in mV schreiben, 250-Hz-Probe über R-Zacken | `uv run python -I protocol/hwtest/decode_pulsebit.py <datei> <ausgabe.csv>` |

Hinweis USB: Das Gerät verlässt nach jeder Sitzung den USB-Modus (`protocol/05` §6.5). Pro Aktivierung geht also ein Skriptlauf.
