# 02 · Transport: USB (HID)

**Stand: Audit-Runde 2.** VID/PID, Write-Pfad (65-B-Reports, Report-ID 0) und Read-Pfad
(64-B-Reads bis 640 B) unabhängig per r2 bestätigt ✔. Korrekturen: K13, K18 (siehe `05` §5).

## 1. Geräteidentifikation

| Parameter | Wert | Beleg |
|---|---|---|
| Bus/Protokoll | **USB-HID** (kein CDC/VCP, kein WinUSB-Bulk) | `hidapi.dll` im App-Ordner, Import-Funktionen `hid_open`, `hid_write`, `hid_read_timeout`, `hid_close` `[SRC-WIN: exe | Import-Directory]` |
| **VID** | **0xC25A** | `hid_open(0xC25A, 0x330E, NULL)` `[SRC-WIN: exe | 0x462730–0x462748]` |
| **PID** | **0x330E** | dito |
| Serial | `NULL` (erstes Match auf VID/PID) | dito |
| Treiber | Windows-Standard-HID-Klasse (kein `.inf` im Installer; `hidapi.dll` nutzt `hid.dll` + SetupAPI). Per Test bestätigt: Windows 11 bindet den Standardtreiber, das Gerät erscheint aber **erst im USB-Modus** | hidapi-Verhalten (hidapi/windows/hid.c); `[HW-USB: 2026-12-11]` (`05` §13.1) |
| Report-ID-Layout | Output-Report 65 Byte, Input-Report 64 Byte | s. u. |

**Hardware-Befund** `[HW-USB: 2026-12-09]` (`05` §6.1): Produkt-String **„Checkme Lite“** (auch bei Aufkleber „Checkme Plus“),
Hersteller „ViATOM“, Seriennummer-Platzhalter `0001A0000000`, Full-Speed. HID-Report-Deskriptor ohne Report-ID,
Usage-Page 0xFF00, Input/Output/**Feature** je 64 B. Das Modell steht erst im Ping-Struct (`03` §4).

> Für **macOS**: Das Gerät erscheint als HID-Gerät (IOHIDManager) mit denselben VID/PID. Per Test bestätigt: hidapi
> (Homebrew 0.16.0) funktioniert ohne Treiber und ohne Freigabe, 65-B-Writes (Report-ID 0) und 64-B-Reads wie unter Windows.
> macOS HID-Stack verhält sich bei Report-IDs wie die anderen hidapi-Backends; die
> Framing-Logik der Windows-App (Report-ID 0x00 als Prefix) ist mit hidapi nativ portierbar.

> Für **Windows** mit Python-`hidapi` 0.16.0 per Test bestätigt `[HW-USB: 2026-12-11]` (`05` §13.1): 65-B-Writes und
> 640-B-Antworten wie oben, Sitzungsregel wie macOS. Nach dem Sitzungsende scheitert `hid_write` mit `0x0000001F`.

## 2. Write-Pfad (Host → Gerät)

`fcn.00462810` = `HidClass::write(buffer, length)` `[SRC-WIN: exe | 0x462810]`:

```
pro Chunk:
  memset(chunk, 0, 65)                    // Output-Report = 65 Bytes
  memcpy(chunk, payload_ptr, min(rest, 64))
  hid_write(dev, chunk, 65)               // → WriteFile, Fehler -1 → Abbruch
```

- **Report-ID = 0x00** (erstes Byte des 65-Byte-Puffers, immer 0).
- Logischer Frame (640 bzw. 1152 Bytes) wird in **64-Byte-Nutzdaten-Chunks** gesendet:
  10×64=640 bzw. 18×64=1152.
- Windows-hidapi reicht den 65-Byte-Puffer direkt an WriteFile weiter
  (Report-ID-Byte inklusive) — der Puffer muss exakt `OutputReportByteLength` (65) lang sein.

## 3. Read-Pfad (Gerät → Host)

`fcn.00462760` = `HidClass::read(dst, timeout_ms)` `[SRC-WIN: exe | 0x462760]`:

```
total = 640 (Default) bzw. Aufrufer-Parameter
acc = 0
while acc < total:
    n = hid_read_timeout(dev, tmp, 64, timeout)   // 1 Input-Report, 64-Byte-Puffer
    if n <= 0: return false                        // Timeout/Fehler → False
    memcpy(dst + acc, tmp, n); acc += n
return true
```

- `hid_read_timeout(dev, buf, 64)` — 64-Byte-Buffer. hidapi **entfernt das Report-ID-Byte**,
  wenn es 0x00 ist (verifiziert gegen hidapi/windows/hid.c: `if (read_buf[0]==0) { bytes_read--; copy read_buf+1 }`).
  → Die gelesenen Daten sind **reine Nutzdaten**, d. h. der akkumulierte 640-Byte-Frame
  enthält **keine** Report-ID-Bits.
- Default-Leseziel = **640 Bytes** pro Frame `[SRC-WIN: exe | 0x46279a: mov ebx, 0x280]`.
  Normale Responses sind **640 B**, Requests **1152 B** (Ausnahme: der Ping-Frame mit 640 × 0x43).
  Einzige Ausnahme beim Lesen: Bei CMD 0x1F (Large-File-Daten) werden **n × 640 B** gelesen (n = 10),
  `push [var_24h]` `[SRC-WIN: exe | 0x4635bc–0x4635c5]`, siehe `03` §3. (Bereinigt Audit-2, K13; vorher stand hier ein
  widersprüchlicher Klammersatz.) Belege: `push 0x280` vor jedem `fcn.00462760`-Aufruf
  `[SRC-WIN: exe | 0x462a65, 0x462b2c, 0x462e99, 0x463082, 0x4631f9, 0x4638bc]`.
- Timeout: pro `HidClass`-Objekt, Feld +4 (`fcn.00462720 = get`, `fcn.00462800 = set`)
  `[SRC-WIN: exe | 0x462720, 0x462800]`. Genutzter Wert um CMD 0x1B: **15000 ms (0x3A98)**
  temporär gesetzt und danach wiederhergestellt `[SRC-WIN: exe | 0x463299, 0x463317]`.
  Der Defaultwert des Objekts ist statisch nicht lesbar → `[HYPOTHESE]` einige 100 ms.

## 4. Erkannte Verbindungslogik (Windows)

- `HidClass` wird pro Geräteobjekt (`CheckmeDevice`+0x08) gehalten `[SRC-WIN: exe | 0x429034]`.
- Öffnen: faul in `fcn.00462a00` (Ping) — `hid_open` nur wenn Handle 0 `[SRC-WIN: exe | 0x462730]`.
- Ping/Device-Detection: siehe `03_protocol_specification.md` §Ping.
- Disconnect: CMD 0x04 (Frame `[AC 04 …]`), Antwort lesen und dann sofort `hid_close`
  (`fcn.00462700`) `[SRC-WIN: exe | 0x462aed–0x462b44]`, Zustand = 0 `[SRC-WIN: exe | 0x429230–0x42924a]`.
- Heartbeat: CMD 0x06 zyklisch in der Geräteüberwachung (`fcn.00429f60`), siehe `03` §3 (H2 geschlossen, Audit-2).
- **USB-Modus am Gerät** `[HW-USB: 2026-12-09]`: Der Nutzer muss ihn am Gerät aktivieren. Nach einer Sitzung verlässt das Gerät ihn wieder.
  Danach scheitern Writes (macOS: `IOHIDDeviceSetReport failed (0xE0005000)`), obwohl das Gerät enumeriert bleibt.
  **Sichere Regel** (`05` §12): genau ein Ping pro Aktivierung → alle Dateien → in Pausen Heartbeat 0x06 jede Sekunde → 0x04. Ein zweiter Ping beendet die Sitzung.

## 5. macOS-/Plattform-Hinweise für die Neuentwicklung

1. **kein COM-Port, keine Baudrate** — das Gerät ist ein HID-Gerät; serielle Parameter sind irrelevant.
2. Nur **ein** VID/PID-Paar wurde statisch gefunden. Wenn weitere Checkme-Modelle andere PIDs
   nutzen (UI-Strings listen `Checkme Pro A/X`, `Pod`, `Plus`, `Lite HDMI/USB`, `ECG`,
   `HeartMate`, `Pulsebit` `[SRC-WIN: exe | Stringtabelle 0x1102a28]`), müssen deren PIDs per
   USBPcap verifiziert werden → Audit-Punkt U1. Hardware: Ein Gerät mit Aufkleber „Checkme Plus“ (Gerätetyp 53)
   nutzt dieselbe PID 0x330E `[HW-USB: 2026-12-09]`.
3. HID-Reads von macOS: `IOHIDDeviceGetReport` bzw. hidapi-mac verhalten sich gleich
   (Report-ID-Handling); hidapi als Bibliothek ist portabel.
4. Der Windows-Code hält **keine** exklusive Abfrage-Reihenfolge ein: pro Frame Write→Read.
   Strikt sequenziell (Halbduplex) (keine Pipelining-Hinweise im Code).

## 6. USB-Pfad unter Android (Vergleich), korrigiert Audit-2, K18

Die bisherige Aussage „PTP-artiger Bulk-Transfer“ war **falsch**. Der Filter
`interfaceClass == 8 && interfaceSubclass == 6 && interfaceProtocol == 80`
`[SRC-AND: com/viatom/vihealth/history/ecg/DataManagerHelper.java:109]` beschreibt
**USB Mass Storage** (Class 0x08 = MSC, Subclass 0x06 = SCSI transparent, Protocol 0x50 = Bulk-Only
Transport), nicht PTP (das wäre Class 0x06). Passend dazu enthält die App die Bibliothek **libaums**
(`me.jahnen.libaums`, SCSI + FAT) `[SRC-AND: DataManagerHelper.java:20; me/jahnen/libaums/core/…]`.

Dieser Pfad gehört **nicht** zum Checkme Pro. Die App nutzt ihn nur für den App-Gerätetyp **88**
`[SRC-AND: com/viatom/vihealth/history/DefaultHistoryFragment.java:103, 157]`, dessen EKG-Dateien als
HL7-XML gelesen werden `[SRC-AND: com/viatom/vihealth/history/ecg/EcgDetailActivity$setChart$1$1.java:81, 122–136]`.
Checkme Pro ist in der App der Gerätetyp **77** (Indiz: `CkProDailyCheckParser` für Typ 77,
`[SRC-AND: EcgDetailActivity.java:441–447]`).

→ Für die Desktop-Neuentwicklung bleibt der **Windows-HID-Pfad** (§1–§4) die einzige
USB-Referenz für Checkme. Unter macOS lässt er sich mit IOHIDManager/hidapi-mac nachbauen.
