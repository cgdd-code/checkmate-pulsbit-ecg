# 01 · Transport: Bluetooth (BLE)

**Stand: Audit-Runde 2** (unabhängige Nachprüfung; Korrekturen sind mit „korrigiert Audit-2, K#“
markiert, die K-Liste steht in `05_audit_and_verification.md` §5).
Quelle: echte ViHealth-APK (`android/ViHealth_2.75.71_APKPure.xapk`, Paket `com.viatom.vihealth`).
Belegformat: `[SRC-AND: <Datei>:<Zeile>]` = dekompilierte Java-Quelle in `work/vihealth_src/sources/`
(jadx). `[SRC-AND-SMALI: …]` = apktool-Smali in `work/vihealth_res/`.

**Hardware-Test BLE (macOS, 2026-12-09, `05` §7):** Das Zielgerät „Checkme Plus“ (ASIN B0BBRGNNLH, USB-Gerätetyp 53, `00` „Zielgerät“) sendet als
„Pulsebit NNNN“ (App-Modell 9, `PulsebitBleInterface`). Es hat dieselben UUIDs und dasselbe Framing wie hier beschrieben.
Belegt `[HW-BLE: 2026-12-09]`: GATT (§2), Antwortformat (§5), INFO, READ_START/CONTENT/END, H16 und H20.

## 1. BLE-Stack der App

- **Nordic BLE-Library** (`no.nordicsemi.android.ble.*`) + **Nordic DFU** (`no.nordicsemi.android.dfu.*`) für Firmware-Updates `[SRC-AND: Manifest/imports]`.
- Vendor-Schicht: **`com.lepu.blepro`** (Lepu-BLE-SDK, unverschleiert im APK enthalten) mit je einer `*BleInterface`-Klasse pro Gerätefamilie: `CheckmeBleInterface`, `CheckmePodBleInterface`, `PulsebitBleInterface`, `Er1/Er2/Er3…`, insgesamt 40+ Familien `[SRC-AND: com/lepu/blepro/ble/]`.
- Permissions (Manifest): `BLUETOOTH_CONNECT`, `BLUETOOTH_SCAN (neverForLocation)`, `BLUETOOTH_ADVERTISE`, Legacy `BLUETOOTH/ADMIN (maxSdk 30)` `[SRC-AND: AndroidManifest.xml]`.
- **Keine Verschlüsselung in der Checkme-Familie** (H9 geschlossen, Audit-2): `BleInterface.encrypt()` `[SRC-AND: com/lepu/blepro/base/BleInterface.java:322–333]` wird nur von anderen Familien aufgerufen (`Er1BleInterface:45`, `Bp2BleInterface:56`, `Sp20BleInterface:65`, `LepodBleInterface:44`, …). `CheckmeBleInterface` und `CommonBleManager` rufen sie nie auf, und `BleServiceHelper.encrypt(int)` `[SRC-AND: com/lepu/blepro/BleServiceHelper.java:3076–3082]` hat keinen Aufrufer.

## 2. GATT-UUIDs (Checkme-Familie, `CommonBleManager`) ✔ Audit-2

`[SRC-AND: com/lepu/blepro/ble/CommonBleManager.java:41–45]`

| Rolle | UUID |
|---|---|
| **Service** | `14839ac4-7d7e-415c-9a42-167340cf2339` |
| **Write** (App → Gerät) | `8B00ACE7-EB0B-49B0-BBE9-9AEE0A26E1A3` |
| **Notify** (Gerät → App) | `0734594A-A8E7-4B1A-A6B1-CD5243059A57` |

Andere Familien nutzen andere Services (z. B. `Pc80BleManager`: FFF0/FFF1/FFF2,
`Lpm311BleManager`: FFE0/FFE1) `[SRC-AND: com/lepu/blepro/ble/*BleManager.java]`.
Für die `Checkme`-Familie gelten die drei UUIDs oben.

**Write-Typ (H10 geschlossen, Audit-2):** `LpBleManager` leitet den Typ aus den Properties der
Write-Characteristic ab. Ist `PROPERTY_WRITE_NO_RESPONSE` (0x04) gesetzt, wird ohne Response
geschrieben (`WRITE_TYPE_NO_RESPONSE`), sonst mit Response (`WRITE_TYPE_DEFAULT`)
`[SRC-AND: com/lepu/blepro/base/LpBleManager.java:214–216]`. Jeder Request wird mit
`writeCharacteristic(...).split()` gesendet. Die Nordic-Library zerlegt ihn dabei automatisch
in Stücke von ATT-MTU − 3 Bytes `[SRC-AND: LpBleManager.java:357]`.

## 3. Verbindungsaufbau ✔ Audit-2

`[SRC-AND: com/lepu/blepro/ble/CheckmeBleInterface.java:396–413]`

```kotlin
manager.connect(device).useAutoConnect(false).timeout(10_000).retry(3, 100)
// danach: requestMtu(247), requestConnectionPriority(1)  (= CONNECTION_PRIORITY_HIGH)
```
- **MTU-Request: 247** `[SRC-AND: CommonBleManager.java:35]`
- **Connection-Priority: 1 (HIGH)** `[SRC-AND: CommonBleManager.java:35]`
- Timeout 10 s, 3 Retries im Abstand von 100 ms `[SRC-AND: CheckmeBleInterface.java:412]`.
- Antwortet das Gerät auf `PING`, ruft die App sofort `syncTime()` auf (`PARA_SYNC` mit JSON `{"SetTIME": …}`)
  `[SRC-AND: CheckmeBleInterface.java:84–88]` (korrigiert Audit-2, K9).
- **Command-Timeout 3000 ms:** `CountDownTimer(LpBleUtil.BB_CLIP_RT_INTERVAL)` mit
  `BB_CLIP_RT_INTERVAL = 3000` `[SRC-AND: com/viatom/lpble/LpBleUtil.java:53]`. Läuft er ab, wird das Event
  `com.lepu.ble.cmd.response.timeout` gesendet und `curCmd = -1` gesetzt `[SRC-AND: CheckmeBleInterface.java:39–55]`.
  Der Timer **startet nur in `sendOxyCmd()`** `[SRC-AND: :256–258]`. `READ_START` geht über
  `dealReadFile()`/`getFileList()` direkt an `sendCmd()` und hat deshalb in der App
  **keinen** Timeout `[SRC-AND: :282–285, :321–324, :508–511]` (korrigiert Audit-2, K9).
  → Eine eigene Implementierung sollte auch für READ_START einen Timeout setzen (Empfehlung: 3 s).

## 4. Advertising-/Namen-Erkennung

Konstanten in `[SRC-AND: com/lepu/blepro/objs/Bluetooth.java:70–77]`:
`"Checkme"`, `"Checkme EX"`, `"CheckmeLE"`, `"Checkme lite A"`, `"CheckmeLP"`, `"Checkme Pod"`,
`"Checkme Pod-WPS"`.

**Zuordnung Name → Modell-ID** (die Reihenfolge der Prüfungen ist wichtig, Audit-2)
`[SRC-AND: Bluetooth.java:572–590]`:

```
if name contains "Checkme lite A"  -> 183
elif name contains "Checkme":
    "Checkme Pod-WPS" -> 114 ; "Checkme Pod" -> 22
    "CheckmeLE" -> 56 ; "CheckmeLP" -> 161 ; "Checkme EX" -> 207
    sonst -> 91  (MODEL_CHECKME = Checkme Pro, Ziel dieser Spezifikation)
```
`MODEL_CHECKME = 91` `[SRC-AND: Bluetooth.java:333]`. Modell 91 → `CheckmeBleInterface`
(Switch in `[SRC-AND: com/lepu/blepro/base/LpWorkManager.java:588ff]`).
Das passt zur Präfixlogik der Windows-App (`Checkme_`, `Pulsebit_`, `HeartMate_`, siehe `03` §4).

**Pulsebit:** Die App nimmt den Namen bis zum ersten Leerzeichen; `"Pulsebit"` → Modell **9** (`MODEL_PULSEBITEX`) → `PulsebitBleInterface`
`[SRC-AND: Bluetooth.java:223, 488, 1121–1124, 1229, 1308–1309]`. Gemessen: Name `"Pulsebit NNNN"` (letzte 4 Ziffern der SN).
**Die Werbung enthält keine Service-UUID und keine Herstellerdaten** `[HW-BLE: 2026-12-09]`. Ein Scanner muss deshalb am Namen filtern.
`PulsebitBleCmd` baut die Requests wie §5 (`AA`, `~cmd`, seq, len, CRC; READ_START mit Name + NUL)
`[SRC-AND: com/lepu/blepro/ble/cmd/PulsebitBleCmd.java:9–70]`. `PulsebitBleInterface` liest zuerst `1dlc.dat`
`[SRC-AND: com/lepu/blepro/ble/PulsebitBleInterface.java:232]`.

## 5. Framing (Checkme-Familie: Request `0xAA`, Response `0x55`, RT `0xA5 0x5A`)

### Request (App → Gerät) ✔ Audit-2 `[SRC-AND: com/lepu/blepro/ble/cmd/CheckmeBleCmd.java:34–153]`

```
Offset  Länge  Inhalt
0x00    1      0xAA  (Magic)
0x01    1      CMD
0x02    1      ~CMD (bitweise invertiert)
0x03    2      seqNo (u16 LE) — nur READ_CONTENT, sonst 0
0x05    2      len   (u16 LE) — Payload-Länge, nur READ_START/PARA_SYNC, sonst 0
0x07    len    Payload
0x07+len 1     CRC-8 über Bytes 0 … 6+len
```
- **READ_START:** Payload = Dateiname ASCII **plus abschließendes NUL-Byte**, `len = strlen + 1`
  `[SRC-AND: CheckmeBleCmd.java:79–96]` (korrigiert Audit-2, K8). Setzt `seqNo = 0`.
- **PARA_SYNC:** Payload = JSON-Text **ohne** NUL, `len = strlen` `[SRC-AND: :128–143]`.
  Zeitsync: `{"SetTIME":"yyyy-MM-dd,HH:mm:ss"}` in **lokaler Zeit des Hosts**
  `[SRC-AND: :145–153; com/lepu/blepro/utils/StringUtilsKt.java:26–31]`.
- **READ_CONTENT:** setzt `seqNo` (LE) und erhöht ihn danach um 1 `[SRC-AND: :54–66]`.
  **READ_END:** setzt `seqNo = 0` zurück `[SRC-AND: :68–77]`.
- `calCRC8(data)` rechnet über `data.length − 1` Bytes, also alles außer dem CRC-Feld
  `[SRC-AND: com/lepu/blepro/ble/cmd/BleCRC.java:7–16]`.
- **CRC-8:** poly 0x07, init 0x00, kein Reflect, kein XorOut (= CRC-8/SMBUS); Check(„123456789“) = `0xF4`.
  Die Tabelle ist byte-identisch mit der Windows-App (`00 07 0E 09 1C 1B 12 15 38 …`, ✔ Audit-2).

**Testvektoren** (berechnet, Audit-2):

| Kommando | Bytes |
|---|---|
| INFO (20) | `AA 14 EB 00 00 00 00 C6` |
| PING (21) | `AA 15 EA 00 00 00 00 8D` |

### Response (Gerät → App) `[SRC-AND: CheckmeBleInterface.java:355–393; CheckmeBleResponse.java:24–49]`

`hasResponse()` setzt die Frames aus dem Notify-Stream zusammen und synchronisiert auf zwei Header-Typen:

1. **`0x55`-Frame** (Antwort auf ein Kommando), **korrigiert Audit-2, K1:**
   ```
   Offset  Länge  Inhalt
   0x00    1      0x55
   0x01    1      status   (0x00 = OK; state = (bytes[1] == 0))
   0x02    1      ~status  (Sync-Bedingung: bytes[1] == ~bytes[2])
   0x03    2      seq/no   (u16 LE)
   0x05    2      len      (u16 LE)
   0x07    len    Payload (content)
   0x07+len 1     CRC-8 über Bytes 0 … 6+len
   ```
   Frame-Länge = `8 + len` `[SRC-AND: CheckmeBleInterface.java:361–362]`. Die CRC wird geprüft
   (`last byte == calCRC8(frame)`). Bei Abweichung wird `ResponseError(type=2)` gesendet `[SRC-AND: :370–378]`.
   Byte 1 ist **nicht** die CMD-ID. Die App ordnet Antworten über ihren Zustand `curCmd` zu
   (immer nur ein offenes Kommando, `busy`-Sperre in `sendOxyCmd`, `[SRC-AND: :221–227]`).
2. **`0xA5 0x5A`-Frame** (Echtzeitdaten, **out of scope**), **korrigiert Audit-2, K2:**
   `[0xA5][0x5A][totalLen u8][?][payload ab Offset 4]`. Byte 2 ist die **Gesamt**länge des Frames
   (1 Byte) `[SRC-AND: CheckmeBleInterface.java:381–387]`, content = `bytes[4 … totalLen)`
   `[SRC-AND: CheckmeBleResponse.java:46–48]`. Es gibt keine CRC-Prüfung. Byte 3 ist unbekannt (H17).
   Robustheit: Ein RT-Frame ruft `clearTimeout()` auf und setzt damit `curCmd = -1`
   `[SRC-AND: :72–77]`. Kommt mitten in einem Download ein RT-Frame, verliert die
   App ihren Zustand. Eine eigene Implementierung sollte RT-Frames verwerfen (H11).

## 6. Command-Tabelle (BLE, Checkme-Familie)

`[SRC-AND: com/lepu/blepro/ble/cmd/CheckmeBleCmd.java:9–17]`

| CMD | Name | Request-Payload | Response-Inhalt | Im Checkme-Pro-Pfad genutzt |
|---|---|---|---|---|
| 21 (`PING`) | Handshake | — | Ack → App sendet `PARA_SYNC` | ja |
| 22 (`PARA_SYNC`) | Zeit/Parameter (**schreibend**) | JSON `{"SetTIME":"yyyy-MM-dd,HH:mm:ss"}`, Ortszeit, 24-h, ohne Leerzeichen, ohne NUL | Ack: status 0 + 4 B Nullen. Am Zielgerät belegt `[HW-BLE: 2026-12-09]` (`05` §11) | ja |
| 20 (`INFO`) | Geräteinfo | — | **JSON** (UTF-8): `Region, Model, HardwareVer, SoftwareVer, LanguageVer, CurLanguage, SN, FileVer, SPCPVer, BranchCode, Application` `[SRC-AND: CheckmeBleResponse.java:494–510]` | ja |
| 3 (`READ_START`) | Datei öffnen | Dateiname + NUL | status; content = fileSize, **u32 LE (4 B)**, gemessen `[HW-BLE: 2026-12-09]` (H16 geschlossen). Fehlt die Datei: status 1, content `09 00 00 00` `[SRC-AND: CheckmeBleInterface.java:114]` | ja |
| 4 (`READ_CONTENT`) | Chunk lesen | (nur seqNo im Header) | content = nächste Datenbytes; `offset += len` `[SRC-AND: :135–153]` | ja |
| 5 (`READ_END`) | Datei schließen | — | Ack | ja |
| 7/8/9 (`READ_LIST_*`) | Listen-Download | — | — | **nein**: definiert und in `sendOxyCmd` behandelt, aber im Checkme-Pro-Pfad nie aufgerufen (korrigiert Audit-2, K10) |

Out-of-Scope (nur referenziert): `OXY_CMD_RT_DATA = 32` (Live-Streaming, CheckmePod)
`[SRC-AND: CheckmePodBleCmd.java:14]`.

**Bezug zur Windows-App:** Beide Apps nutzen dieselbe CRC-8, dieselben Dateinamen und dieselben
`.dat`-Formate. Die Draht-Framings unterscheiden sich. Abgleich in `03_protocol_specification.md` §8.

## 7. Datei-Download-Flow für Checkme Pro (Modell 91), korrigiert Audit-2, K3/K4

**Bisherige Annahme (falsch):** `1dlc.dat` sei ein Master- bzw. Listen-Index.
**Tatsächlich** ist `1dlc.dat` die Daily-Check-Liste von **Benutzer 1** (`usersId + "dlc.dat"` →
ListType 0 `[SRC-AND: CheckmeBleInterface.java:199–200]`). Sie ist nur der fest verdrahtete Default der
generischen Methode `mo33getFileList()` `[SRC-AND: :313–326]`. Für Modell 91 benutzt die App den typisierten
Pfad `getFileList(type, userId)` `[SRC-AND: CheckmeBleInterface.java:469–516]`, der aus `ListType` und
User-ID den Dateinamen bildet:

| ListType | Datei | | ListType | Datei |
|---|---|---|---|---|
| 0 | `<userId>dlc.dat` | | 5 | `tmp.dat` |
| 1 | `ecg.dat` | | 6 | `slm.dat` |
| 2 | `oxi.dat` | | 7 | `<userId>ped.dat` |
| 3 | `<userId>nibp.dat` | | 8 | `usr.dat` |
| 4 | `<userId>glu.dat` | | 9 | `<userId>bpcal.dat` |

Ablauf (`CheckmeProBleFileDownloaderImpl`, `LpBleUtil`, `BaseBleFileDownloader`):

```mermaid
sequenceDiagram
    participant A as App
    participant D as Gerät (Checkme Pro, Modell 91)
    A->>D: connect, MTU 247, Prio HIGH, Notify an
    A->>D: PING  [AA 15 EA 00 00 00 00 8D]
    D-->>A: [55 00 FF …] OK
    A->>D: PARA_SYNC {"SetTIME":"yyyy-MM-dd,HH:mm:ss"}
    D-->>A: OK
    A->>D: INFO  [AA 14 EB 00 00 00 00 C6]
    D-->>A: OK + JSON (SN, Model, SoftwareVer, BranchCode …)
    Note over A,D: Unterablauf "Datei lesen(name)": READ_START name\0 → OK+fileSize → READ_CONTENT (seqNo 0,1,2…) bis offset == fileSize → READ_END
    A->>D: Datei lesen("usr.dat")  (ListType 8: Benutzerliste, 27 B je Eintrag)
    loop je Benutzer u (UserInfo.id) und je gewünschtem ListType
        A->>D: Datei lesen("ecg.dat") bzw. "<u>dlc.dat" / "slm.dat" / …
        Note over A: ecg.dat → EcgRecord[10 B] → recordName = yyyyMMddHHmmss
        loop je neuem recordName (Duplikate gegen lokale DB übersprungen)
            A->>D: Datei lesen("<yyyyMMddHHmmss>")  ← EKG-Wellenformdatei (EcgFile), ohne Endung
        end
    end
```

Belege:
- Benutzerliste: `getUserList()` → `checkmeGetFileList(model, 8, 0)` → `usr.dat`
  `[SRC-AND: com/viatom/lpble/LpBleUtil.java:706–708]`. Typisierte Listen: `LpBleUtil.getFileList(91, type, userId)`
  `[SRC-AND: LpBleUtil.java:572–578]` → `CheckmeBleInterface.getFileList(type, userId)` `[SRC-AND: :469–516]`.
- Auswertung der Liste je Typ: DLC/ECG/SLM liefern Record-Namen, OXY/BP/GLU/TEMP/PED werden direkt als
  Liste gespeichert, USER liefert die Benutzer `[SRC-AND: com/viatom/lpble/download/CheckmeProBleFileDownloaderImpl.java:106–170]`.
- Download der einzelnen Records: `toDownloadFiles[i]` (= `recordName`) → `LpBleUtil.readFile(name, model)` →
  `CheckmeBleInterface.dealReadFile()` → `READ_START name` `[SRC-AND: com/viatom/lpble/download/BaseBleFileDownloader.java:214–221, 444–447; CheckmeBleInterface.java:268–287]`.
- `recordName` = `getTimeString(year, month, day, hour, minute, second)` = `yyyyMMddHHmmss` mit
  führenden Nullen `[SRC-AND: CheckmeBleResponse.java:1278–1300; com/lepu/blepro/utils/StringUtilsKt.java:13–15]`.
- Gegenprobe Windows: Die Windows-App bildet die lokalen Dateinamen genauso, über
  `sprintf("%04d%02d%02d%02d%02d%02d", Jahr, Monat, Tag, Std, Min, Sek)` `[SRC-WIN: exe | 0x468868 in fcn.00468710; String @0x1508330]`.
- Antworten mit Endung `.dat` lösen Listen-Events aus (`get.file.list*`), alle anderen Datei-Events
  (`read.file.*`) `[SRC-AND: CheckmeBleInterface.java:106–110, 139–144, 175–180]`.

Fehler- und Randfälle:
- `READ_START` mit `state == false` (status ≠ 0) → `read.file.error` bzw. `get.file.list.error`
  `[SRC-AND: CheckmeBleInterface.java:105–113]`.
- `fileSize <= 0` → sofort `READ_END` `[SRC-AND: :127–129]`.
- Ist am Ende `offset != fileSize`, gilt die Datei als fehlerhaft `[SRC-AND: :166–174]`.
- Fortsetzen abgebrochener Downloads: Das Protokoll hat **kein Offset-Feld**. Die App vergleicht nur
  lokal eine Teildatei mit `fileSize` und löscht sie, wenn die Größen nicht passen `[SRC-AND: :115–125]`.
  → Für eine Neuimplementierung gilt: abgebrochene Dateien immer vollständig neu lesen.

## 8. macOS/CoreBluetooth-Hinweise

- CoreBluetooth liefert keine MAC-Adressen. Geräte deshalb über den Advertising-Namen erkennen (§4, gleiche
  Prüfreihenfolge). Ein Service-UUID-Filter `14839ac4-…` reicht nicht: Der Pulsebit sendet die UUID nicht in der Werbung `[HW-BLE: 2026-12-09]`.
  Die Geräte-Identität ist danach die `SN` aus `INFO`.
- Write-Typ wie in der App aus `characteristic.properties` ableiten (§2): `.writeWithoutResponse`, wenn
  gesetzt, sonst `.withResponse` (korrigiert Audit-2, H10).
- Requests länger als `peripheral.maximumWriteValueLength(for:)` selbst in Stücke teilen
  (entspricht Nordic `.split()`). Das Gerät setzt die Stücke über `len` wieder zusammen.
  READ_START mit Dateiname ist höchstens 9 + 14 Bytes lang und passt meist in ein Stück.
- Notify-Daten kommen fragmentiert. Wie in `hasResponse()` in einen Puffer schreiben und
  Frames über `0x55` + (`b1 == ~b2`) + `len` + CRC herauslösen.
- Windows (WinRT/BLE) gilt analog. Pairing/Bonding wird im Code nicht angefordert (kein `createBond`
  im Checkme-Pfad). macOS verbindet **ohne Pairing**, auf dem Mac erschien keine Abfrage `[HW-BLE: 2026-12-09]` (H20 geschlossen).
  Windows 11 ebenso: keine Kopplungsabfrage, gleiche GATT-Struktur, Dateien byte-identisch zu USB `[HW-BLE: 2026-12-11]` (`05` §13.2).
- MTU: macOS und Windows handeln 131 aus (keine eigene Anforderung möglich) `[HW-BLE: 2026-12-11]`. Eine READ_CONTENT-Antwort mit 512 B Nutzlast kommt in
  mehreren Notifications. Der Puffer aus dem vorigen Punkt setzt sie wieder zusammen `[HW-BLE: 2026-12-09]`.
- Device Information (0x180A) und Battery (0x180F) gibt es auch, sie sind aber unbrauchbar (Hersteller/Modell = Bytesalat,
  Batterie 0 %). Identität und Version aus dem INFO-JSON nehmen `[HW-BLE: 2026-12-09]`.

## 9. Offene Punkte → `05_audit_and_verification.md`

- H11: Kommen RT-Frames (`A5 5A`) während eines Downloads? (Robustheit siehe §5.)
- H17: Byte 3 des RT-Frames (out of scope).
- ~~H16~~ (u32) und ~~H20~~ (kein Pairing) per Hardware geschlossen (`05` §7).
