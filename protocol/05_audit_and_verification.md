# 05 · Audit & Verification Guide

Aktualisiert nach Analyse der echten ViHealth-APK (BLE) — Hypothesen H4, H6, H7 sind
statisch **geschlossen**; neue Punkte für BLE/Android ergänzt.

**Audit-Runde 2 (zweiter Agent):** unabhängige Nachprüfung von Android und Windows plus Vertiefung der offenen
Punkte. Das Ergebnis steht in **§5** (Bestätigungen, Korrekturen K1–K18, neue Prüfpunkte A27–A40). Das Register in §2 ist
aktualisiert: H2, H3, H9, H10, H12 und H18 sind geschlossen, H13 und H15 präzisiert, H16 und H17 neu.

## 1. Reproduzierbarkeit

```bash
# SHA-256 der Artefakte
shasum -a 256 android/ViHealth_2.75.71_APKPure.xapk windows/checkme_browser_pro_setup_v2.5.0_signed.exe

# XAPK entpacken (Original nicht anfassen)
unzip -oq android/ViHealth_2.75.71_APKPure.xapk -d work/xapk

# Android-Quellen + Ressourcen (Belegbasis der SRC-AND-Zitate)
jadx -d work/vihealth_src --no-res work/xapk/com.viatom.vihealth.apk
apktool d -f -o work/vihealth_res work/xapk/com.viatom.vihealth.apk

# Windows-Seite (unverändert gültig)
innoextract -e -d work/windows_src windows/checkme_browser_pro_setup_v2.5.0_signed.exe
r2 -q -e bin.cache=true -e scr.color=0 -c 'aaa; s 0x462730; pdf; s 0x462d10; pdf' \
  work/windows_src/app/Checkme\ Browser\ Pro.exe
```

Kern-Prüfpunkte Android (`work/vihealth_src/sources/`):

| # | Behauptung | Prüfen an |
|---|---|---|
| A13 | GATT-UUIDs `14839ac4… / 8B00ACE7… / 0734594A…` | `com/lepu/blepro/ble/CommonBleManager.java:41–45` |
| A14 | MTU 247 + Prio 1 + Connect-Timeout/Retries | `CommonBleManager.java:35`, `CheckmeBleInterface.java:396–410` |
| A15 | Request-Framing `[AA][cmd][~cmd][seq][len][payload][CRC8]` | `com/lepu/blepro/ble/cmd/CheckmeBleCmd.java` |
| A16 | CRC-8 identisch zur Windows-App (Tabelle, poly 0x07) | `BleCRC.java` vs. `work/crc8.bin` |
| A17 | Response-Framing `[55]…`, `state = bytes[1]==0`, RT `A5 5A` | `CheckmeBleResponse.java:24–95`, `CheckmeBleInterface.java:330–381` |
| A18 | Command-IDs 3/4/5/7/8/9/20/21/22 (+RT 32) | `CheckmeBleCmd.java:9–17`, `CheckmePodBleCmd.java:14` |
| A19 | DeviceInfo-JSON-Felder | `CheckmeBleResponse.java:479–540` |
| A20 | ~~`1dlc.dat` als Listen-Index~~ → `1dlc.dat` = Daily-Check-Liste User 1 (K3) | `CheckmeBleInterface.java:199–200, 313–326` ↔ Windows-String 0x1106cb4 |
| A21 | Dateinamen inkl. `<usersId>`-Präfixe | `CheckmeBleInterface.java:196–216` |
| A22 | `EcgFile`-Layout (21-B-Header, int16-LE-Samples, 4033/3145632 mV) | `CheckmeBleResponse.java:921–1060`, `ByteUtils.java:81–83` |
| A23 | `EcgRecord` 10 B (y/m/d/h/m/s/mode/result/voice) | `CheckmeBleResponse.java:1278–1360` ↔ Windows `0x4651c0` |
| A24 | Delta-Kompression (`0x80/0x7F/0x81`-Escapes) | `DataConvert.java:unCompressAlgECG` |
| A25 | ~~Android-USB = PTP-Bulk~~ → **USB Mass Storage** (Class 8/Sub 6/Proto 0x50 = SCSI-BOT, `libaums`), nur App-Gerätetyp 88, **nicht** Checkme (K18) | `DataManagerHelper.java:109`, `DefaultHistoryFragment.java:103` |
| A26 | Nordic DFU für Firmware-Updates | `no/nordicsemi/android/dfu/*` |

Windows-Prüfliste (A1–A12) bleibt unverändert gültig (siehe Git-Historie der ersten Fassung
bzw. `docs/03`-Belege).

## 2. `[HYPOTHESE]`-Register (Stand Audit-Runde 2)

**Geschlossen (statisch belegt):**
- ~~H4~~ Record-Bytes 7/8/9 = measureMode/result/voice (`EcgRecord`, `OxyRecord`, `DlcRecord`).
- ~~H6~~ BLE-UUIDs, MTU, Connect-Verhalten (siehe A13/A14).
- ~~H7~~ ECG-Sample-Format (int16 LE) + ADC→mV (`×4033/3145632`, plus WaveEcgView-Tabelle je Typ).
- ~~H2~~ (Audit-2) CMD 0x06 = Heartbeat/Online-Check; Erfolg = beliebige Antwort; 2. Versuch nach 100 ms → „Device offline.“ (A33).
- ~~H3~~ (Audit-2) Ping-Struct +0x05… = SN als C-String; Platzhalter nur bei leerer SN (A34).
- ~~H9~~ (Audit-2) Checkme-Familie unverschlüsselt: `encrypt()` wird nur von anderen Familien aufgerufen (A35).
- ~~H10~~ (Audit-2) Write-Typ aus Characteristic-Properties (0x04 → no response), `.split()` auf MTU−3 (A36).
- ~~H12~~ (Audit-2) Gespeicherte Samples **250 Hz**; `waveDecompress` (500 Hz) nur Anzeige (A30).
- ~~H18~~ (Audit-2) Xref des Windows-Namensformats `%04d%02d%02d%02d%02d%02d`: `fcn.00468710` @0x468868 (A28).

**Geschlossen (Hardware-Test USB, 2026-12-09, §6):**
- ~~H1~~ AC-Response-Kopf = `CA 00 00 00`: Byte 0 = 0xCA (Antwort-Magic), Byte 1 = Status, Bytes 2–3 = 0x0000 (kein `~status`). In allen 5 Antworttypen identisch.
- ~~H14~~ Windows-/USB-Pfad: 250 Hz, `mV = raw × 4033/3145632` bestätigt (Herzfrequenz aus R-Zacken bei 250 Hz = Header-HR). Gilt für das Pulsebit-Dateiformat (§6), A31 damit ebenfalls erledigt.
- ~~H15~~ Byte 0x27F jeder Antwort = CRC-8 (poly 0x07) über 0x000–0x27E (5/5 Antworttypen, alle 0x0C-Chunks).

**Geschlossen (Hardware-Test Messarten, 2026-12-09, §9):**
- ~~H21~~ `measureMode` = Anlagevariante: 1 Hände (Lead I), 2 Knie (Lead II), 5 Bauch (Lead II), 6 Brust (Chest Lead), 3 Kabel Handgelenke (Lead I), 4 Kabel Brust (Lead II).

**Geschlossen (Hardware-Test BLE, 2026-12-09, §7):**
- ~~H16~~ READ_START-Antwort: content = 4 B, fileSize u32 LE (`02 3B 00 00` = 15106).
- ~~H20~~ Kein Pairing nötig (macOS/CoreBluetooth, Pulsebit). Unter Windows 11 (WinRT) ebenso: keine Kopplungsabfrage, kein Eintrag in der Geräteliste (§13).

**Weiterhin offen:**

| ID | Hypothese | Verifikation |
|---|---|---|
| H5 | Windows-Holter 5-Byte-Header (App überspringt ihn, Daten ab +5; Audit-2) | Sniffer + echte Datei |
| H8 | Windows-Default-Read-Timeout | Konstruktor/Sniffer-Timing |
| H11 | RT-Frames (`A5 5A`) während Downloads gemischt? (App würde dabei `curCmd` verlieren → Client verwirft RT-Frames). BLE-Test 2026-12-09: Der Parser hätte solche Frames verworfen, nicht geprüft | Sniffer / Rohmitschnitt der Notifications |
| H13 | Native-Filter-Koeffizienten. Audit-2: betrifft **nur die Anzeige**, gespeicherte Daten sind ungefiltert. Libs: `libfastecgfilterandroid.so`, `liboffline-lib.so`, `libonline-lib.so` (`04` §8) | ARM-Disassembly, nur falls Vendor-identische Anzeige gewünscht |
| H17 | Byte 3 im BLE-RT-Frame (out of scope) | HCI-Snoop |
| H19 | Quelle der 27-B-Records in Windows: `usr.dat` oder `xusr.dat` | USBPcap (0x0B-Dateiname) |
| H22 | Pulsebit-Header Bytes 24–43 (in allen Testdateien 0). `result` 0 und 0xFFFFFFFF sind per Hardware belegt (§10). Die Einzelbits (Fast/Slow HR, AF, …) sind nur statisch belegt; der Nutzer verzichtet bewusst auf einen Test | Aufnahme mit entsprechendem Gerätebefund |
| H24 | DlcRecord Bytes 9–14 beim Zielgerät: Byte 9 = 1 bei „Poor Signal“, sonst 0 (Kurzbefund?). Byte 10/13 gelegentlich mit wechselnden Werten (0x2C; 0xBD/0xBD; 0xFD/0x02), sonst 0. Speicherreste oder Bedeutung? | weitere Aufnahmen mit Befund |
| H26 | Aufnahmen mit 60 s und 5 min (am Gerät einstellbar laut Eigentümer): Haben sie ebenfalls Nenndauer × 250 + 1 Samples und `hrsDataSize` = 2 × Nenndauer? Ist eine 5-min-Aufnahme nur mit Kabel (measureMode 3/4) möglich? | Je eine Aufnahme 60 s und 5 min (Kabel) aufnehmen und auslesen |
| H25 | `usr.dat`-Gewichtsfeld beim Zielgerät: 65 = kg oder ×10? (Android-Checkme-Parser teilt durch 10) | nur relevant, falls das Gerät je Werte speichert |
| H23 | USB-Sitzungsende (Rest): Beendet ein **zweiter Ping** die Sitzung, oder eine Pause ohne Heartbeat nach einem Dateitransfer? Beides trat zusammen auf (§12). Für die Implementierung nicht nötig (sichere Regel in §12); der Nutzer verzichtet auf den Trenn-Test | Ping → Datei → 5 s ohne Heartbeat → 0x06 |

## 3. Hardware-Capture-Plan

### 3.1 BLE (für 01_transport_bluetooth.md)
1. Android: Entwickleroptionen → **Bluetooth HCI Snoop Log** aktivieren; ViHealth verbinden; btsnoop_hci.log via adb ziehen.
2. Erwartungen im Log: ATT-MTU-Exchange 247, GATT-Write auf `8B00ACE7…` mit `[AA …]`-Frames (ATT-Opcode 0x52 = Write Command, falls die Characteristic WRITE_NO_RESPONSE anbietet, sonst 0x12), Notify auf `0734594A…` mit `[55 00 FF …]`-Antworten, READ_START `usr.dat` → `ecg.dat` → `yyyyMMddHHmmss`-Dateien, READ_CONTENT mit hochzählender seqNo.
   Prüfen: H11 (A5 5A während Download?), H16 (Länge des READ_START-content), Testvektoren `AA 14 EB 00 00 00 00 C6` / `AA 15 EA 00 00 00 00 8D` im Log.
3. macOS (nRF Connect): Advertising-Namen der Checkme-Familie bestätigen; Service-UUID sichtbar?
4. Windows-Gerät (USB) parallel: gleiche Aufzeichnungen per Checkme Browser Pro ziehen → `.dat`-Inhalte byte-gleich vergleichen (A23/A22).

### 3.2 USB (Windows; Ergebnisse des Mac-Tests siehe §6)
Wireshark + USBPcap: Ping 640×0x43, CMD 0x1B-Count, 0x0B/0x0C-Größen/Chunks, **0x0D** nach jeder Datei, 0x06-Heartbeat, 0x1E (+0x23 = 0x0A)/0x1F (6400-B-Antworten)/0x20.
Prüfen: H5 (5-B-Header), H19 (Dateiname der 27-B-Liste). H1, H14 und H15 sind per Hardware-Test geschlossen (§6).
Ein Mitschnitt mit einem Checkme Pro (Gerätetyp 0/19) entfällt: Ziel ist nur das Checkme Plus aus §6 (`00` „Zielgerät“). H5 und H19 betreffen nur den Checkme-Pro-Pfad.

### 3.3 Android-USB (entfällt für Checkme, K18)
Der OTG-Pfad ist USB Mass Storage für ein anderes Gerät (App-Gerätetyp 88). Für Checkme ist kein Capture nötig.

## 4. Compliance-Grenzen

- Original-Binaries nur gelesen (jadx/apktool/innoextract/r2); keine Modifikation.
- Kein Umgehen von Verschlüsselung: falls `externalEncryptKey`/`encryptCmdTimer` (H9)
  für die Zielfamilie relevant wird, Mechanismus dokumentieren, nicht umgehen.
- Zweck: Interoperabilität; entpackte Binaries nicht weiterverbreiten.

## 5. Audit-Runde 2: Ergebnis der unabhängigen Nachprüfung

**Vorgehen:** Analyse nach dem ursprünglichen Auftrag eigenständig wiederholt, nur lesend. Hashes der Originale und
der Arbeitskopien geprüft (`unzip -p … | shasum` = `work/xapk/com.viatom.vihealth.apk`). Android aus jadx-Quellen
und apktool-Smali (für die nicht dekompilierte Methode `CkProMainViewModel.doSaveData`), Windows mit radare2
(`aac`, `axt`, `pd`, `p8`). Danach Abgleich mit `docs/00–04` und dem Schema.

### 5.1 Bestätigt ✔
GATT-UUIDs, MTU 247, Prio HIGH, Connect 10 s/3×100 ms · Request-Framing 0xAA · CMD-IDs · CRC-8 (EXE-Tabelle @0x1507fb0
== poly-0x07-Tabelle == `BleCRC.Table_CRC8`; CRC-8/SMBUS, Check 0xF4) · VID/PID 0xC25A/0x330E · HID-Write 65 B mit Report-ID 0 ·
HID-Read 64 B bis 640 B · AC-Frame (Magic, CMD, Name @0x0F, CRC @0x47F) · 0x0B/0x0C-Semantik · EcgFile-Header 21 B ·
int16 LE · Faktor 4033/3145632 · EcgRecord 10 B / DlcRecord 17 B / OxyRecord 12 B · measureMode-Texte · DeviceInfo-JSON-Felder.

### 5.2 Korrekturen
| # | Doc | Bisher | Korrekt | Beleg |
|---|---|---|---|---|
| K1 | 01, 03 §8, Schema | BLE-Response `[55][cmd][~cmd]` | `[55][status][~status][seq][len][payload][crc]` | `CheckmeBleInterface.java:361`, `CheckmeBleResponse.java:40–48` |
| K2 | 01 | RT `[A5][5A][len:2]` | `[A5][5A][totalLen u8][?][payload@4]` | `CheckmeBleInterface.java:381–387` |
| K3 | 00/01/03/04, Schema | `1dlc.dat` = Master-Index | Daily-Check-Liste von User 1; echte Kette `usr.dat` → je User/Typ | `CheckmeBleInterface.java:199–200, 313–326, 469–516`, `LpBleUtil.java:706–708` |
| K4 | 01 | Download-Diagramm | Wellenformdatei = `recordName` `yyyyMMddHHmmss` ohne Endung | `CheckmeProBleFileDownloaderImpl.java:117–158`, EXE `0x468868` |
| K5 | 04 | `dlc.dat` hat 2-B-Header `00 00` | kein Header; `00 00` gehört zum app-internen Container | `CheckmeBleResponse.java:666–677`, Smali `CkProMainViewModel.smali:808–836` |
| K6 | 04, Schema | 0,0012815 mV/LSB (780,3) | **0,00128210 mV/LSB (779,97)** | Arithmetik; `WaveEcgView.java:89–91` |
| K7 | Schema | `waveData.offset = 21` | `21 + hrsDataSize` | `CheckmeBleResponse.java:972–976` |
| K8 | 01 | READ_START-Payload „Dateiname“ | Dateiname + NUL, len = strlen+1; SetTIME-Format | `CheckmeBleCmd.java:79–96`, `StringUtilsKt.java:26–31` |
| K9 | 01 | Zeilenzitate, Timeout ohne Wert | 3000 ms; kein Timer für READ_START | `LpBleUtil.java:53`, `CheckmeBleInterface.java:256–258` |
| K10 | 01 | CMD 7/8/9 im Ablauf | im Checkme-Pro-Pfad ungenutzt | Aufrufersuche |
| K11 | 03 | Offset `0x003 12` (Überlappung) | `0x004 11` | EXE `0x462d85` |
| K12 | 03 | Struct-Feld `+0x25` | Objekt-Offset (= Struct +0x15) | EXE `0x42917e` |
| K13 | 02 | widersprüchlicher Klammersatz | Requests 1152 B, Responses 640 B (0x1F: n×640) | EXE-Aufrufstellen |
| K14 | 00 | XAPK ohne Hash | SHA-256 ergänzt | `shasum` |
| K15 | 03, Schema | — | **CMD 0x0D = Datei schließen** | EXE `0x4631be–0x4631ff` |
| K16 | 03, Schema | Dword @+0x23 = Blockindex | Burst-Länge n = 10 | EXE `0x46337b, 0x463391, 0x463418, 0x463c4f` |
| K17 | 03 | „Sync-State 16+8+2+1 B“ | 27-B-UserInfo-Records; 16+8+2+1 = Kopiersequenz des Compilers | EXE `0x467574–0x4675e7, 0x468826` |
| K18 | 00/02/05 | Android-USB = PTP | USB Mass Storage (libaums), nur Gerätetyp 88 | `DataManagerHelper.java:109` |

### 5.3 Neue Prüfpunkte (Audit-2)
| # | Behauptung | Prüfen an |
|---|---|---|
| A27 | Typisierte Listen-Dateinamen je ListType/User | `CheckmeBleInterface.java:469–516` |
| A28 | Windows-Wellenform-Dateiname per `sprintf("%04d%02d%02d%02d%02d%02d")` | `r2 -c 'aac; s 0x468868; pd -12; pd 4'` (String @0x1508330) |
| A29 | BLE-Response-Header `[55][status][~status]` | `CheckmeBleInterface.java:356–372` |
| A30 | 250 Hz: `EX_ECG_TXT_BUFFER = "F-0-01,250,II,779.97,"` und Verwendung beim Speichern | `com/viatom/baselib/a.java:13`; `grep -n "baselib/a;->c" work/vihealth_res/smali_classes2/com/viatom/vihealth/home/viewmodel/CkProMainViewModel.smali` (Z. 844, 1772) |
| A31 | Plausibilität `waveDataSize/2/250 ≈ hrsDataSize/2` | echte Datei (Hardware) |
| A32 | CMD 0x0D | `r2 -c 's 0x4631a5; pd 20'` |
| A33 | CMD 0x06 = Heartbeat | `r2 -c 'aac; axt @ 0x429800'` → `fcn.00429f60`; Strings „ping failed.“/„ Device offline.“ |
| A34 | Ping-Struct SN/Platzhalter/Version | `work/fn_429000.txt` 0x429051–0x42917e |
| A35 | Keine Verschlüsselung Checkme | `grep -rn "encrypt()" work/vihealth_src/sources/com/lepu/blepro/ble/` (kein Checkme-Treffer) |
| A36 | Write-Typ/Split | `LpBleManager.java:214–216, 357` |
| A37 | Keine Response-CRC-Prüfung (Windows) | `r2 -c 'aac; axt @ 0x463910'` (11 Aufrufe, alle Request-Frames) |
| A38 | Burst-Länge n @+0x23 | `work/fn_463340.txt` 0x46337b/0x463391/0x463418; `work/fn_463c20.txt` 0x463c4f |
| A39 | 27-B-UserInfo (Android) ↔ 27-B-Records (Windows) | `CheckmeBleResponse.java:2751–2895`; `work/fn_4674b0.txt` |
| A40 | Name→Modell-Regel (Checkme Pro = 91) | `Bluetooth.java:572–590` |

### 5.4 Reproduktion (Audit-2)
```bash
# Integrität der Arbeitskopie
unzip -p android/ViHealth_2.75.71_APKPure.xapk com.viatom.vihealth.apk | shasum -a 256   # == work/xapk/… (ffa04df7…)
# CRC-Tabelle aus der EXE vs. poly 0x07, Testvektoren
r2 -q -e bin.cache=true -c 'p8 256 @ 0x1507fb0' "work/windows_src/app/Checkme Browser Pro.exe" > /tmp/t.hex
python3 -I -c "
t=bytes.fromhex(open('/tmp/t.hex').read().strip())
g=bytes(((lambda c:[c:=((c<<1)^7)&255 if c&128 else (c<<1)&255 for _ in range(8)][-1])(i)) for i in range(256))
crc=lambda d:__import__('functools').reduce(lambda c,b:g[c^b],d,0)
print(t==g, hex(crc(b'123456789')), bytes([0xAA,0x14,0xEB,0,0,0,0,crc(bytes([0xAA,0x14,0xEB,0,0,0,0]))]).hex())"
# erwartet: True 0xf4 aa14eb00000000c6
# Xrefs (Windows)
r2 -q -e bin.cache=true -c 'aac; axt @ 0x463910; axt @ 0x429800; axt @ 0x463340' "work/windows_src/app/Checkme Browser Pro.exe"
# Native-JNI-Exporte (Filter)
for l in libfastecgfilterandroid liboffline-lib libonline-lib; do unzip -p work/xapk/config.armeabi_v7a.apk lib/armeabi-v7a/$l.so | strings | grep ^Java_; done
```

## 6. Hardware-Test USB (macOS, 2026-12-09)

**Aufbau:** macOS (Apple Silicon), Homebrew-`hidapi` 0.16.0 + Python-Binding `hidapi`, Gerät per USB im
„USB-Modus“. Nur lesende Befehle (Ping, 0x0B, 0x0C, 0x0D, 0x04), exakt wie `fcn.00462d10`/`fcn.00462a00` sie bilden.
Keine Schreib-, Lösch- oder Firmware-Befehle. Belegform in den Docs: `[HW-USB: 2026-12-09]`.
Rohdaten (Gesundheitsdaten) liegen **nicht** im Repo.

### 6.1 Gerät

| Merkmal | Beobachtung |
|---|---|
| Handelsname / Kauf | „Checkme Plus“, Amazon-ASIN **B0BBRGNNLH** |
| Aufkleber | „Checkme Plus“ |
| USB-Deskriptor | VID 0xC25A, PID 0x330E ✔, Hersteller „ViATOM“, Produkt **„Checkme Lite“**, Seriennummer `0001A0000000` (Platzhalter), bcdDevice 0x0100, Full-Speed |
| HID-Report-Deskriptor | `06 00 FF 09 01 A1 01 15 00 26 FF 00 75 08 95 40 09 01 81 01 95 40 09 01 91 01 95 40 09 01 B1 01 C0`: Usage-Page 0xFF00, **keine Report-ID**, Input/Output/Feature je 64 B ✔ (`02` §1) |
| Ping-Struct | Gerätetyp **0x35 = 53** („Pulsebit EX“ in `fcn.0042a700`), SN `XXXXXXXXXX`, Version V2.2 (Struct +0x16/+0x15) |

Der USB-Produktname und der Aufkleber sagen also nichts über den Ablauf. Maßgeblich ist der Gerätetyp im Ping-Struct.

### 6.2 Antwort-Frames

Alle Antworten (Ping, 0x0B, 0x0C, 0x0D, 0x04) sind 640 B lang, beginnen mit `CA 00 00 00` und tragen an 0x27F eine
korrekte CRC-8 über 0x000–0x27E (H1, H15 geschlossen). Beim Ping überschreibt das Gerät nur die ersten 0x20 Bytes.
Die Bytes 0x20–0x27E sind ein Echo des Request-Puffers (0x43). Eine Implementierung darf die Bytes hinter der Nutzlast
also nicht als Daten lesen.

### 6.3 Ablauf für Gerätetyp 53 (`PulsebitDownloadStrategy`)

Für Typ 53 wählt die App einen eigenen Ablauf `[SRC-WIN: exe | 0x41c2d4, 0x422927]`
(vtable 0x01508284, RTTI `.?AVPulsebitDownloadStrategy@@`, Einstieg 0x4669d0 → `fcn.00466a40`):

1. `1dlc.dat` laden (String @0x15082b4) über `fcn.00463b40` → `fcn.00462d10` (0x0B → 0x0C … → 0x0D) `[SRC-WIN: exe | 0x466a8a, 0x466ab8]`.
2. Die lokale Kopie in **17-B-Records** lesen (`QIODevice::read(buf, 0x11)`), Anzahl = `size/17` `[SRC-WIN: exe | 0x466b36–0x466b66]`.
3. Je Record den Namen aus Jahr (u16), Monat, Tag, Std, Min, Sek bilden (Format `yyyyMMddHHmmss`) `[SRC-WIN: exe | 0x466b70–0x466bf2]`.
   Ist der Datensatz schon in der DB (`fcn.0041cc70`), wird er übersprungen. Sonst wird die Datei über `fcn.00463b40` geladen `[SRC-WIN: exe | 0x466c6c–0x466c96]`.

Kein 0x1B-Count, keine `usr.dat`. Android macht es genauso: `curFileName = "1dlc.dat"`
`[SRC-AND: com/lepu/blepro/ble/PulsebitBleInterface.java:232]`, 17-B-Records `[SRC-AND: com/lepu/blepro/ble/cmd/PulsebitBleResponse.java:552–558]`.

### 6.4 Gemessene Sitzung

| Schritt | Ergebnis |
|---|---|
| Ping | Status 0, Typ 53 |
| 0x0B `1dlc.dat` | Größe 17 B → 1 Record: `EA 07 0C 09 0D 2E 1A xx 00 …` = 2026-12-09 13:46:26, HR = Bytes 7–8 ✔ (`04` §2 DlcRecord) |
| 0x0B `20261209134626` | Größe 15106 B; 0x0C liefert sequenziell je 635 B (24 Chunks) |
| Datei | 44 B Header + 60 B HR-Serie + 15002 B Samples = 15106 B ✔ (Pulsebit-`EcgFile`, `04` §3a) |
| Samples | 7501 → 30,0 s bei 250 Hz = `hrsDataSize/2` ✔; Werte −0,36 … +0,97 mV |
| Frequenzprobe | Herzfrequenz aus dem Median-RR-Abstand **bei 250 Hz** = Header-HR (bei 500 Hz wäre sie doppelt so hoch) |

### 6.5 Verhalten des USB-Modus (H23)

Nach jeder Sitzung verlässt das Gerät den USB-Modus. Danach scheitert `hid_write` unter macOS mit
`IOHIDDeviceSetReport failed (0xE0005000)`, obwohl das Gerät weiter enumeriert ist. Pro Aktivierung ist also **eine**
Sitzung möglich: Ping → alle Dateien → 0x04. Ein Reader muss alle Dateien in einer offenen Verbindung holen.

### 6.6 Neue Prüfpunkte

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A41 | Modellname je Gerätetyp (0/19 Pro, 3 Plus, 53 Pulsebit EX, …) | `r2 -c 'aac; s 0x42a700; af; pdf'` (Switch, 55 Fälle) |
| A42 | Strategiewahl Typ 53 | `pd 7 @ 0x422920` (`cmp eax, 0x35`) |
| A43 | Pulsebit-vtable | TypeDescriptor 0x01538ccc → COL 0x0150f2b0 → vtable 0x01508284 (`pxw 0x30 @ 0x01508284`) |
| A44 | Pulsebit-Ablauf | `work/fn_0x466a40.txt` |
| A45 | Response-Kopf/CRC | Hardware: `CA 00 00 00`, CRC an 0x27F |
| A46 | 250 Hz im USB-Pfad | Hardware: Sample-Count und R-Zacken-HR |

### 6.7 Reproduktion (Kern)

```python
# pip install hidapi   (macOS: brew install hidapi)
import hid
d = hid.device(); d.open(0xC25A, 0x330E)
def send(b): [d.write(b"\x00" + b[i:i+64]) for i in range(0, len(b), 64)]   # 65-B-Output-Reports
def recv():  # 640 B aus 64-B-Input-Reports
    r = b""
    while len(r) < 640: r += bytes(d.read(64, 1000))
    return r
def frame(cmd, name=b""):  # 1152 B, CRC-8 an 0x47F (crc8 wie §5.4)
    f = bytearray(1152); f[0], f[1] = 0xAC, cmd; f[0x0F:0x0F+len(name)] = name; f[0x47F] = crc8(f[:0x47F]); return bytes(f)
send(b"\x43" * 640); ping = recv()                    # ping[4] = Gerätetyp
send(frame(0x0B, b"1dlc.dat")); size = int.from_bytes(recv()[4:8], "little")
data = b""
while len(data) < size: send(frame(0x0C, b"1dlc.dat")); data += recv()[4:4+min(635, size-len(data))]
send(frame(0x0D)); recv(); send(frame(0x04)); recv(); d.close()
```

## 7. Hardware-Test BLE (macOS, 2026-12-09)

**Aufbau:** macOS, CoreBluetooth über `bleak` 1.1.1 (Python), dasselbe Gerät wie §6. Nur lesende Befehle (INFO, READ_START/CONTENT/END,
GATT-Reads). Belegform `[HW-BLE: 2026-12-09]`. Rohdaten nicht im Repo.

| Punkt | Beobachtung |
|---|---|
| Advertising | Name `"Pulsebit NNNN"`, RSSI ≈ −46 dBm, **keine** Service-UUID, keine Herstellerdaten |
| Verbindung | ohne Pairing (H20), MTU 131 (macOS) |
| GATT | `14839ac4…` mit `8b00ace7…` (**nur** write-without-response) und `0734594a…` (notify, CCCD) ✔ `01` §2. Dazu Device Information 0x180A und Battery 0x180F (Werte unbrauchbar) |
| INFO (CMD 20) | Request `AA 14 EB 00 00 00 00 C6` ✔ Testvektor. Antwort `55 00 FF 00 00 00 01` + 256 B (JSON, mit NUL aufgefüllt) + CRC: `{"Region":"CE","Model":"6644","HardwareVer":"CC","SoftwareVer":"020200","LanguageVer":"1","CurLanguage":"English","FileVer":"1.0","SPCPVer":"1.0","Application":"MODE_HOME","SN":"XXXXXXXXXX","BranchCode":"15080001"}` |
| READ_START | `AA 03 FC 00 00 09 00 "1dlc.dat" 00 55` → `55 00 FF 00 00 04 00` + u32 Größe (H16) |
| READ_CONTENT | seq in Bytes 3–4, ab 0 hochgezählt. Die Antwort spiegelt die seq. Nutzlast ≤ **512 B** (`len = 0x0200`), letzte Antwort kürzer |
| READ_END | `AA 05 FA 00 00 00 00 21` → `55 00 FF 00 00 04 00` + 4 B |
| CRC | alle Antworten korrekt (CRC-8 über alles außer dem letzten Byte) |
| Dateien | `1dlc.dat` 34 B (2 Records), zwei Wellenformdateien je 15106 B (44-B-Header, `04` §3a), je ≈ 11 s (≈ 1,4 KB/s) |
| **USB ↔ BLE** | `20261209134626` per USB und per BLE **byte-identisch** (SHA-256 gleich). Die Dateiformate sind transportunabhängig (A22/A23) |

### 7.1 Neue Prüfpunkte

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A47 | Pulsebit-Namensregel (Split am Leerzeichen → Modell 9) | `Bluetooth.java:1121–1124, 1229, 1308–1309` |
| A48 | Pulsebit-Requests wie Checkme | `PulsebitBleCmd.java:9–70` |
| A49 | READ_START-Größe u32, Blockgröße 512 B | Hardware (§7) |
| A50 | USB- und BLE-Datei identisch | Hardware: `cmp` beider Downloads |

## 8. Hardware-Test Mehrbenutzer (BLE, 2026-12-09)

**Ablauf:** Zielgerät, nur lesende BLE-Befehle (READ_START/CONTENT/END). Vier Stände:

| Stand | `1dlc.dat` | `2dlc.dat`–`4dlc.dat`, `xusr.dat` | `usr.dat` |
|---|---|---|---|
| Ein-Benutzer-Betrieb, 2 Aufnahmen | 34 B (2 Records, Byte 15 = 0) | fehlen | 108 B, Plätze A–D |
| Zwei-Benutzer-Betrieb, + Aufnahme „B“ | 51 B (+1 Record, Byte 15 = **2**) | fehlen | unverändert (byte-gleich) |
| + Aufnahme „A“ | 68 B (+1 Record, Byte 15 = **1**) | – | unverändert |

Die neuen Records:
```
15:16:19 (B)  ea 07 0c 09 0f 10 13 xx 00 00 2c 00 00 00 ff 02 00
15:22:49 (A)  ea 07 0c 09 0f 16 31 xx 00 00 bd 00 00 bd ff 01 00
```

- **Byte 15 = Benutzer** (0 = Ein-Benutzer-Betrieb, 1 = A, 2 = B), Android-Beleg `PulsebitBleResponse.java:613`.
- Die Wellenformdatei der B-Aufnahme hat denselben 44-B-Header ohne Benutzerfeld (Bytes 24–43 = 0). Bestehende Aufnahmen bleiben unverändert.
- **Fehlende Datei:** READ_START antwortet mit `55 01 FE … len 4`, Nutzlast `09 00 00 00` (Status 1, Code 9).
- Folge für ein Ausleseprogramm: nur `1dlc.dat` lesen und nach Byte 15 gruppieren. Die Namen A–D stehen in `usr.dat`.
  Die Original-Programme lesen ebenfalls nur `1dlc.dat` und sehen deshalb alle Benutzer.

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A51 | Benutzerbyte 15 | `PulsebitBleResponse.java:613` + Hardware (0/1/2) |
| A52 | Eine Liste für alle Benutzer | Hardware: `2dlc.dat`–`4dlc.dat` fehlen im Zwei-Benutzer-Betrieb |
| A53 | Fehlercode „Datei fehlt“ | Hardware: Status 1, Nutzlast `09000000` |

## 9. Hardware-Test Messarten (BLE, 2026-12-09)

Der Nutzer hat nacheinander je eine Aufnahme in den Messarten aufgezeichnet, die das Gerät anbietet (Reihenfolge notiert).
Danach wurden per BLE nur die neuen Aufnahmen gelesen (nur lesende Befehle).

| Aufnahme | Messart am Gerät | Byte 20 (`measureMode`) | erwartet (App-Bericht) |
|---|---|---|---|
| 4 frühere Aufnahmen | intern, Hand–Hand „Lead I“ | 1 | 1 ✔ |
| 15:48:16 | intern, Knie + rechter Daumen „Lead II“ | **2** | 2 ✔ |
| 15:49:22 | intern, Bauch + rechter Daumen „Lead II“ | **5** | 5 ✔ |
| 15:50:26 | intern, linke Brust + rechter Daumen „Chest Lead“ | **6** | 6 ✔ |
| 15:51:58 | Kabel, Handgelenke | **3** | 3 ✔ |
| 15:52:54 | Kabel, Brust | **4** | 4 ✔ |

Bei allen 9 Aufnahmen: `filterMode` 0, `result` 0 (Regular), Header-Bytes 24–43 = 0, Benutzerbyte wie erwartet.
In den neuen Listeneinträgen sind die Bytes 9–14 wieder 0 (bzw. Byte 14 = 0xFF). Die Werte 0x2C/0xBD aus §8 traten nur direkt nach dem Umschalten auf (H24).

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A54 | measureMode-Tabelle | `EcgNewReportActivity.java:241–272` + Hardware (6/6 Werte) |

## 10. Hardware-Test Gerätebefund „Poor Signal“ (BLE, 2026-12-09)

Der Nutzer hat durch Bewegung eine gestörte Aufnahme erzeugt (Benutzer B, Kabel/Handgelenke). Das Gerät zeigte **„Poor Signal“**.

```
DlcRecord 15:58:18  ea 07 0c 09 0f 3a 12 | 00 00 | 01 | fd 00 00 02 ff | 02 | 00
                    Zeit                 | hr=0  | B9 | 10–14          | user B
EcgFile-Header      3c 00 9a 3a 00 00 | hr 0 | st 0 | qrs 0 | pvcs 1 | qtc 0 | result ff ff ff ff | mode 03 | filter 00 | qt 0 | 24–43: 0
```

- `result = 0xFFFFFFFF` = „Unable to analyze“ in der App, „Poor Signal“ am Gerät ✔ (`04` §3a).
- `measureMode` 3, Benutzer 2 wie erwartet. Die Wellenform hat die normale Länge (7501 Samples), die HR-Serie enthält plausible Werte.
- Der Nutzer hat den Test „erhöhte Herzfrequenz“ bewusst ausgelassen. Die Einzelbits bleiben statisch belegt (H22).

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A55 | `result` 0xFFFFFFFF = Poor Signal | Hardware + `ExEcgDiagnosis.java:216–218` |

## 11. Hardware-Test Uhrzeit (BLE, 2026-12-09), erster schreibender Befehl

**Freigabe:** Der Nutzer hat diesen schreibenden Befehl ausdrücklich freigegeben. Die Hersteller-App sendet ihn ebenfalls, beim Koppeln
und in den Geräteeinstellungen (`BindScannerFragment.java:1552ff`, `BaseDeviceSettingActivity.java:296`). Skript: `protocol/hwtest/ble_settime.py`.

| Punkt | Beobachtung |
|---|---|
| Vorher | Gerät 4:02 PM, Mac 16:03 (von Hand gestellt, ≈ 1 min nach; das Gerät zeigt nur Minuten) |
| Request | `AA 16 E9 00 00 21 00` + `{"SetTIME":"2026-12-09,16:06:43"}` (33 B) + CRC `96`, gesendet beim Sekundenwechsel |
| Antwort | `55 00 FF 00 00 04 00 00 00 00 00 EA`: Status 0, 4 B Nullen, CRC ok |
| Nachher | Gerät und Mac springen gleichzeitig um. Die Anzeige bleibt im 12-h-Format (nur Anzeige, gesendet wird 24 h) |
| Auslesen der Uhr | **kein Befehl bekannt** (INFO-JSON ohne Zeit, USB-Ping-Struct ohne Zeit). Die Abweichung ist also nicht messbar, nur korrigierbar |

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A56 | SetTIME-Format und Ack | `PulsebitBleCmd.java:104–130`, `StringUtilsKt.java:26–31` + Hardware |

## 12. Hardware-Test USB-Sitzung (macOS, 2026-12-09), nur lesend

Skripte: `protocol/hwtest/usb_session_test.py`, `protocol/hwtest/usb_heartbeat_test.py`.

**Lauf 1:** Ping → **10 s Pause** → `1dlc.dat` (0x0B/0x0C/0x0D) ✔ → 5 s Pause → zweiter Ping: keine Antwort → 0x04: Write bricht nach 1024 B ab (`0xE0005000`).

**Lauf 2:** Ping → `1dlc.dat` (187 B, 11 Records) ✔ → **direkt danach** EKG-Datei `20261209161055` (15106 B, 24 Chunks) ✔
→ **10 × Heartbeat 0x06** im 1-s-Abstand ✔ (alle mit `CA 00 00 00` + CRC beantwortet) → zweiter Ping: keine Antwort → 0x04: Abbruch wie oben.

Ergebnis:
- Eine Pause von 10 s direkt nach dem Ping ist unschädlich.
- **Mehrere Dateien in einer Sitzung** funktionieren (wie `PulsebitDownloadStrategy`, `03` §5a).
- **Heartbeat 0x06** hält die Sitzung offen und wird beantwortet.
- Ein **zweiter Ping** in einer laufenden Sitzung wird nicht beantwortet, danach ist das Gerät für Writes weg. Die Windows-App pingt nur einmal pro Erkennung.
- Nach dem Sitzungsende bleibt das Gerät enumeriert, nimmt aber keine Writes an. Bis der Nutzer den USB-Modus neu aktiviert, ist das Gerät für ein Programm nicht von einem aktiven Gerät zu unterscheiden. Erst ein beantworteter Ping zeigt die Bereitschaft.

**Sichere Regel für die Implementierung (L5):** pro Aktivierung **genau ein Ping** → alle Dateien am Stück → in Pausen **jede Sekunde 0x06** →
am Ende **0x04** → `hid_close`. Ein Gerät gilt erst als bereit, wenn ein Ping beantwortet wird. Ist es nur enumeriert, mit Wiederholung im
Abstand von ≈ 1,5 s warten, bis es antwortet.

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A57 | Mehrere Dateien pro USB-Sitzung | Hardware, Lauf 2 |
| A58 | Heartbeat 0x06 hält die Sitzung | Hardware, Lauf 2 |

## 13. Hardware-Test Windows (USB + BLE, 2026-12-11)

**Aufbau:** Windows 11 Pro (x64), Python 3.12 über uv, `hidapi` 0.16.0 (Windows-Backend, `hid.dll`), `bleak` 3.1.0 mit
WinRT-Backend, Realtek-Bluetooth-Adapter. Dasselbe Gerät wie §6/§7 (Typ 53, Firmware 2.2). Skripte aus `protocol/hwtest/`
und das Programm selbst (CLI und GUI, jeweils mit einem Test-Archiv). Nur lesende Befehle, außer dem freigegebenen SetTIME (s. u.).
Belegform `[HW-USB: 2026-12-11]` / `[HW-BLE: 2026-12-11]`. Rohdaten nicht im Repo.

### 13.1 USB

| Punkt | Beobachtung |
|---|---|
| Enumeration | **Nur im USB-Modus.** Vorher meldet sich das Gerät bei Windows gar nicht (kein Eintrag im Geräte-Manager, auch kein „unbekanntes Gerät“). Im USB-Modus: `USB\VID_C25A&PID_330E` als „USB-Eingabegerät“ + „HID-konformes, vom Hersteller definiertes Gerät“, Windows-Standardtreiber, kein eigener Treiber. Deskriptor wie §6.1 (ViATOM / „Checkme Lite“, Usage-Page 0xFF00, Seriennummer-Platzhalter) |
| Write-Pfad | 65-B-Output-Reports mit Report-ID 0 (`protocol/usb.split_reports`) werden angenommen (`OutputReportByteLength` = 65, `02` §2) |
| Ping | 640 B, `CA 00 00 00`, CRC an 0x27F ok, Typ 53, V2.2; Antwort nach ≈ 0,3 s |
| Einzeldatei | Ping → 0x0B/0x0C/0x0D (`1dlc.dat`, 16 Records à 17 B) → 0x04: alle Antworten 640 B mit gültiger CRC, Sitzung ≈ 0,5 s |
| Mehrere Dateien + Heartbeat | wie §12 Lauf 2: `1dlc.dat` + EKG-Datei (15106 B, 24 Chunks, ≈ 1,5 s) → 10 × 0x06 beantwortet → zweiter Ping ohne Antwort |
| Sitzungsende | Der Write nach dem zweiten Ping bricht bei Offset 1024 ab: `hid_write/GetOverlappedResult: (0x0000001F)` (`ERROR_GEN_FAILURE`, „Ein an das System angeschlossenes Gerät funktioniert nicht“). Gleiches Verhalten wie macOS (`0xE0005000`), anderer Fehlercode |
| Programm (`read --usb`) | `UsbLink.open_when_ready` wartet, bis der USB-Modus aktiv ist, dann alle 16 Aufnahmen in einer Sitzung, 0 Fehler |

### 13.2 BLE

| Punkt | Beobachtung |
|---|---|
| Werbung | `Pulsebit NNNN`, keine Service-UUID, keine Herstellerdaten (wie §7). WinRT liefert anders als CoreBluetooth eine MAC-Adresse (`XX:XX:XX:XX:XX:XX`) |
| Verbindung | **ohne Pairing** (H20): keine Kopplungsabfrage, danach kein Eintrag `BTHLE\DEV_…` in der Windows-Geräteliste. Aufbau ≈ 3 s |
| MTU | **131** (wie macOS) |
| GATT | wie §7: `14839ac4…` mit `8b00ace7…` (nur write-without-response) und `0734594a…` (notify + CCCD); 0x180A/0x180F unbrauchbar |
| Dateien | INFO, `1dlc.dat`, `usr.dat` (108 B) und 16 Wellenformdateien, alle CRCs ok. Je Datei 30 READ_CONTENT-Blöcke in ≈ 11 s (≈ 1,4 KB/s, wie macOS) |
| **USB ↔ BLE** | alle 16 Aufnahmen und `1dlc.dat` per USB und per BLE **byte-identisch** (SHA-256) |
| Programm (`read --ble`) | Suche über den Namen und über `--address`: alle 16 Aufnahmen importiert, beim zweiten Lauf alle als vorhanden übersprungen |
| SetTIME | einmal über `read --ble --set-time`, **vom Nutzer freigegeben**: Status 0, Gerät zeigt danach die PC-Ortszeit (Zeitzone W. Europe) |

### 13.3 GUI

„Über Bluetooth auslesen“, Abbrechen während des Verbindens und „Über USB auslesen“ (`gui/worker.ReadWorker`, `asyncio.run` im
Worker-Thread) liefen ohne Fehler und ohne Hänger. Das Archiv enthält danach genau die 16 Aufnahmen, keine Duplikate. bleak/WinRT
funktioniert also im Worker-Thread neben der Qt-Hauptschleife.

### 13.4 Hinweise für Windows

- `python -I` ignoriert `PYTHONUTF8`. Die Skripte geben Zeichen wie „→“ aus, und die Konsole (cp1252) bricht dann mit
  `UnicodeEncodeError` ab. Unter Windows deshalb `uv run python -I -X utf8 protocol/hwtest/…` aufrufen.
- „Gerät nicht gefunden“ bei USB heißt meist: USB-Modus noch nicht aktiv. Erst dann erscheint das Gerät im Geräte-Manager.

| ID | Prüfpunkt | Beleg |
|---|---|---|
| A59 | USB unter Windows: Enumeration nur im USB-Modus, HID-Standardtreiber, 65-B-Reports | Hardware §13.1 |
| A60 | USB-Sitzungsregel L5 gilt unter Windows (Fehler `0x1F` nach dem zweiten Ping) | Hardware §13.1 |
| A61 | BLE unter Windows ohne Pairing, MTU 131, Dateien byte-identisch zu USB | Hardware §13.2 |
