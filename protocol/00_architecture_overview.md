# 00 · Architektur-Übersicht & Artefakte

**Update:** Enthält jetzt Android (echte ViHealth-APK) und Windows.

**Stand: Audit-Runde 2** (zweiter Agent, unabhängige Nachprüfung). Bestätigungen sind mit ✔ markiert, Korrekturen
(K1–K18) und geschlossene Hypothesen stehen in `05_audit_and_verification.md` §5.

## Zielgerät

Alle Hardware-Tests (`05` §6 USB, §7 BLE) liefen mit **diesem einen Gerät**. Es ist das Zielgerät der Spezifikation.

| Merkmal | Wert | Quelle |
|---|---|---|
| Handelsname | **Checkme Plus** (Viatom) | Amazon-Angebot, ASIN **B0BBRGNNLH**; Aufkleber auf dem Gerät „Checkme Plus“ |
| USB-Kennung | VID 0xC25A / PID 0x330E, Produkt-String „Checkme Lite“, Hersteller „ViATOM“ | `[HW-USB: 2026-12-09]` |
| Gerätetyp im Ping-Struct | **53** (Windows-Name „Pulsebit EX“) → `PulsebitDownloadStrategy` | `[HW-USB: 2026-12-09]` |
| BLE-Name | „Pulsebit NNNN“ → App-Modell 9 (`PulsebitBleInterface`) | `[HW-BLE: 2026-12-09]` |
| INFO-JSON | `Model "6644"`, `Region "CE"`, `HardwareVer "CC"`, `SoftwareVer "020200"`, `BranchCode "15080001"` | `[HW-BLE: 2026-12-09]` |
| Firmware (USB-Ping) | V2.2 | `[HW-USB: 2026-12-09]` |
| Benutzer | Ein- oder Zwei-Benutzer-Betrieb (A/B), `usr.dat` mit 4 festen Plätzen A–D. **Alle Aufnahmen in `1dlc.dat`**, Benutzer = Byte 15 (0 = Einzelbetrieb, 1 = A, 2 = B) | `[HW-BLE: 2026-12-09]`, `05` §8 |

Die Seriennummer des Testgeräts steht in `05` §6/§7.
**Checkme Pro und die übrigen Modelle sind nicht Ziel dieses Projekts.** Die Abschnitte dazu (Gerätetyp 0/19,
`CheckmeProDownloadStrategy`, `usr.dat`/`ecg.dat`, BLE-Modell 91) bleiben als statischer Nebenbefund stehen. Sie werden
nicht weiter verfolgt.

> **Kernergebnis für das Zielgerät (Checkme Plus, Typ 53):** USB-HID mit AC-Frames oder BLE-GATT mit `AA`/`55`-Frames →
> `1dlc.dat` (17-B-Records) → Wellenformdateien `yyyyMMddHHmmss` → `EcgFile` mit **44-B-Header** (`04` §3a): int16 LE,
> **250 Hz**, `mV = raw × 4033/3145632`. Beide Wege liefern byte-identische Dateien. Keine Verschlüsselung.
>
> **Nebenbefund Checkme Pro (nur statisch, nicht Ziel):** BLE-GATT mit `0xAA`-Requests und `0x55`-Responses
> (`01`) oder USB-HID mit AC-Frames (`02`/`03`). Die Benutzerliste `usr.dat` → Listen `ecg.dat` / `<id>dlc.dat` →
> Wellenformdateien mit Namen `yyyyMMddHHmmss` → `EcgFile`: int16 LE, **250 Hz**, `mV = raw × 4033/3145632`
> (`04`). Keine Verschlüsselung in der Checkme-Familie.
>
> **Hardware-Test USB (2026-12-09, `05` §6):** Ein Gerät mit Aufkleber „Checkme Plus“ meldet Gerätetyp 53 (Pulsebit EX) und
> läuft über einen eigenen, einfacheren Ablauf: `1dlc.dat` → Wellenformdateien, `EcgFile` mit 44-B-Header (`03` §5a,
> `04` §3a). Antwort-Kopf `CA 00 00 00`, Antwort-CRC an 0x27F und 250 Hz sind gemessen.
> **Hardware-Test BLE (2026-12-09, `05` §7):** Dasselbe Gerät heißt per BLE „Pulsebit NNNN“, braucht kein Pairing und liefert per
> INFO/READ_* dieselben Dateien **byte-identisch** wie per USB. READ_START-Größe = u32, Blöcke ≤ 512 B.

## 1. Untersuchte Artefakte

| Datei | SHA-256 | Befund |
|---|---|---|
| `android/ViHealth_2.75.71_APKPure.xapk` | `253db2030bf86e3378ef47b2aba4d38078041fee23018ebc8f8b4f7f8cebbbd3` (XAPK, 61 MB); Base-APK `com.viatom.vihealth.apk`: `ffa04df7c7cd9d29c0e2de9ff298abd6c76bf9d23d7ae1a49f1334c481d13f59` (K14, Audit-2) | **Echte ViHealth-App** (`package="com.viatom.vihealth"` `[SRC-AND: AndroidManifest.xml]`). XAPK = ZIP: Base-APK `com.viatom.vihealth.apk` (3 Dex) + `config.armeabi_v7a.apk` (Native-Libs) + Sprach-/Dichte-Splits. Enthält das **unverschleierten Lepu-BLE-SDK `com.lepu.blepro`** — die zentrale Protokollquelle. |
| ~~`android/vihealth.apk` (alte Datei)~~ | `c4a3ae2e…` | War **Aptoide** (`cm.aptoide.pt`), durch die XAPK ersetzt. Nur als Warnbeleg relevant. |
| `windows/checkme_browser_pro_setup_v2.5.0_signed.exe` | `22921ced48cf733e15c44e21183d88625a8015aca8b06885ba1c705e10e7c4b7` ✔; entpackt: `Checkme Browser Pro.exe` `74903160269b1772ff0ff82c3f58b5fa9048548cf3cfddcc80ec094640916013` (PE32 i386, MSVC 2019, Build 2021-10-26, PDB `…Desktop_Qt_5_15_2_MSVC2019_32bit-Release…`), `hidapi.dll` `3612ef4d…f238` | Inno-Setup-6.1-Installer → native Qt-5.15.2-C++-App „Checkme Browser Pro" (Vendor: Shenzhen Viatom Technology Co., Ltd). |

## 2. Technologie-Fingerprint (Android)

- `com.viatom.vihealth` (App), `com.viatom.lpble` (Geräteschicht), `com.lepu.blepro` (BLE-SDK, **unverschleiert**), `com.viatom.baselib` (Cloud/Netz), `com.vihealth.db` (Room/Realm-DB).
- **Nordic BLE-Library + Nordic DFU** (`no.nordicsemi.android.ble/dfu`) `[SRC-AND: imports]`.
- Drittanbieter: `cn.icomon.icdevicemanager` (BLE-Waagen/Thermometer), Gson, LiveEventBus, OkHttp.
- Manifest: `BLUETOOTH_CONNECT/SCAN/ADVERTISE`, `uses-feature android.hardware.usb.host` (OTG) `[SRC-AND: AndroidManifest.xml]`.

## 3. Transportschichten im Vergleich

| Aspekt | Windows (Checkme Browser Pro) | Android (ViHealth) |
|---|---|---|
| USB | **HID** via hidapi, VID `0xC25A` / PID `0x330E` `[SRC-WIN: exe \| 0x462730]` | Für Checkme **keiner**. Der USB-OTG-Pfad der App ist **USB Mass Storage** (Class 8/Subclass 6/Proto 0x50 = SCSI-BOT, Lib `libaums`) und nur für App-Gerätetyp 88 (anderes EKG-Gerät, HL7-XML) `[SRC-AND: com/viatom/vihealth/history/ecg/DataManagerHelper.java:109; DefaultHistoryFragment.java:103]` (korrigiert Audit-2, K18) |
| Bluetooth | **keiner** (keine bth-Imports) | **BLE/GATT**, Service `14839ac4-7d7e-415c-9a42-167340cf2339`, Write `8B00ACE7-…`, Notify `0734594A-…`, MTU 247, Prio HIGH `[SRC-AND: CommonBleManager.java:35–45]` |
| Framing | 640/1152-B-Frames, Magic `0xAC` in Frame[0], CMD in Frame[1], CRC-8 @0x47F `[SRC-WIN: exe \| 0x462d10]` | Request `[0xAA][cmd][~cmd][seq:2][len:2][payload][CRC-8]`, Response `[0x55][status][~status][seq:2][len:2][payload][CRC-8]` (K1), RT `[0xA5 0x5A][totalLen]…` `[SRC-AND: CheckmeBleCmd/CheckmeBleResponse]` |
| Checksumme | **CRC-8, poly 0x07, init 0, MSB-first** (Tabelle @VA 0x1507fb0) | **dieselbe CRC-8** (byte-identische Tabelle, `BleCRC.calCRC8` über `len-1` Bytes) `[SRC-AND: BleCRC.java]` |
| Geräteinfo | Ping 640×0x43 → 30-B-Struct; CMD 0x21 → JSON `BranchCode` | CMD 20 `INFO` → **JSON**: Region/Model/HardwareVer/SoftwareVer/SN/FileVer/SPCPVer/BranchCode/Application `[SRC-AND: CheckmeBleResponse.DeviceInfo]` |
| Aufzeichnungsliste | CMD 0x1B (Count) + Listen-Dateien; Wellenformdateien `yyyyMMddHHmmss` (`sprintf` @0x468868) | `usr.dat` → je User/Typ `ecg.dat`, `<id>dlc.dat`, … → Wellenformdateien `yyyyMMddHHmmss` `[SRC-AND: CheckmeBleInterface.java:469–516]`. `1dlc.dat` ist nur die Daily-Check-Liste von User 1, kein Index (korrigiert Audit-2, K3) |
| Record-Dateien | `ecg/oxi/dlc/nibp/ped/slm/spc/tmp/oxi_T/glu/rec .dat` + `dev.dat/devi.dat/usr.dat/xusr.dat` | `ecg.dat`, `oxi.dat`, `tmp.dat`, `usr.dat`, `slm.dat`, `<user>bpcal.dat`, `<user>nibp.dat`, `<user>dlc.dat`, `<user>ped.dat`, `<user>glu.dat` `[SRC-AND: CheckmeBleInterface.java:181–212, 469–516]` |
| Krypto | keine (CRC-8 only) | keine in der Checkme-Familie (H9 geschlossen, Audit-2) |

> **Schlussfolgerung für die Eigenentwicklung:** Die Windows- und Android-Implementierungen
> sprechen unterschiedliche Draht-Protokolle (unterschiedliche Magics/Framing), teilen aber
> CRC-8, JSON-Geräteinfo, Dateinamenkonvention und die Datenformate der `.dat`-Inhalte.
> Für die Desktop-App (Windows/macOS): Windows-AC-Protokoll über USB-HID **und** das
> BLE-Protokoll aus `01_transport_bluetooth.md` implementieren.

## 4. Kernklassen

**Android:** `CheckmeBleInterface` (+Pod/Le/Lp/Pulsebit-Varianten) — Verbindung, Commands, Download;
`CheckmeBleResponse` — alle Response-Parser (DeviceInfo, EcgFile, OxyList, DlcList, …);
`CheckmeProBleFileDownloaderImpl` (Download-Orchestrierung); `CheckmeBleCmd`/`BleCRC` (Framing).

**Windows:** `HidClass`, `CheckmeDevice`, `CheckmeProDownloadStrategy`, `CheckmeProSyncStrategy`
(RTTI in `work/rtti_classes.txt`).

## 5. Systemübersicht

```mermaid
flowchart LR
    subgraph Android[ViHealth]
        A1[BleService / LpWorkManager] --> A2[CheckmeBleInterface]
        A2 --> A3[CheckmeBleResponse-Parser]
        A3 --> A4[(Room/Realm DB + Dateien)]
    end
    subgraph Windows[Checkme Browser Pro]
        W1[DeviceManager] --> W2[HidClass]
        W2 --> W3[AC-Frame-Protokoll]
        W3 --> W4[(SQLite db_checkme.db)]
    end
    DEV((Checkme/Viatom\nGerät)) -- BLE GATT --> A1
    DEV -. "(USB-OTG Mass Storage: nur anderes Gerät, K18)" .-> A4
    DEV -- USB HID --> W2
```

## 6. Werkzeuge & Arbeitsverzeichnis

- Tools (Homebrew): jadx, apktool, 7zz, innoextract, radare2 + OpenJDK 27. Ghidra ist nicht installiert (für Audit-2 nicht nötig: r2 `aac`/`axt` reichte für Xrefs).
- `work/xapk/` — entpacktes XAPK; `work/vihealth_src/` — jadx-Quellen (Belegbasis für `SRC-AND:`); `work/vihealth_res/` — apktool-Ressourcen; `work/windows_src/` — Inno-Entpackung; `work/fn_*.txt` — r2-Dumps (Windows).
- Disassembly/Quellen nie als Wahrheit für Runtime-Werte (z. B. dynamisch gesetzte QStrings) behandeln — siehe Audit-Punkte in `05`.
