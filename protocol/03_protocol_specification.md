# 03 · Anwendungsprotokoll (AC-Frame-Protokoll)

Alle Fakten stammen aus der statischen Analyse von `Checkme Browser Pro.exe` (Qt-App); Adressen sind VAs im PE.
Belegformat: `[SRC-WIN: exe | <VA>]`.

**Stand: Audit-Runde 2.** Framing, CRC, 0x0B/0x0C, VID/PID unabhängig per r2 bestätigt ✔.
Korrekturen/Ergänzungen: K1, K3, K11, K12, K15 (**neues CMD 0x0D**), K16 (Feld @+0x23), K17
(27-B-Datensätze = UserInfo), H2/H3 geschlossen, H15 präzisiert. Details in `05` §5.

## 1. Framing

### Request (Host → Gerät), 1152 Bytes `[SRC-WIN: exe | 0x462d10, 0x463340]`

```
Offset  Länge  Inhalt
0x000   1      0xAC        Magic
0x001   1      CMD-ID
0x002   2      0x0000
0x004   11     0x00 …      reserviert (Nullen)            (korrigiert Audit-2, K11)
0x00F   20     Payload: Dateiname, ASCII, NUL-terminiert (strcpy, für Datei-Kommandos)
0x023   4      dword LE: n = Burst-Länge in 640-B-Paketen, nur CMD 0x1E/0x1F (n = 10)
               (korrigiert Audit-2, K16: kein Block-Index, siehe §3)
0x027   0x458  0x00 …      Rest Nullen
0x47F   1      CRC-8 über Bytes 0x000–0x47E (s. §2)
```
Der Frame wird je Request mit `memset(…,0,0x480)` bzw. `memset(+4,0,0x47C)` genullt; danach werden
`dword[0] = 0x??AC` (Magic + CMD, Bytes 2–3 = 0) und der Name gesetzt `[SRC-WIN: exe | 0x462d61–0x462d85, 0x462dfb–0x462e19]`.
Länge exakt **0x480 = 1152** (`push 0x480` vor `hid_write`-Wrapper `[SRC-WIN: exe | 0x462e81]`).

### Ping-/Detection-Frame (Sonderfall), 640 Bytes `[SRC-WIN: exe | 0x462a2e–0x462a4f]`

```
640 Bytes, alle = 0x43 ('C'), KEIN CRC, KEIN 0xAC-Magic
```
Response-Layout siehe §4.

### Response (Gerät → Host), 640 Bytes

```
Offset  Länge  Inhalt
0x000   1      0xCA  Antwort-Magic (Request: 0xAC) [HW-USB: 2026-12-09]; von der App nicht ausgewertet
0x001   1      Status; 0x00 = OK (Quellname „ACKCMD_OK" aus Debug-String
               „Get file large start ack code != ACKCMD_OK." [SRC-WIN: exe | 0x1507f2c])
0x002   2      0x0000 [HW-USB: 2026-12-09] (unbenutzt in allen analysierten Handlern)
0x004   …      Payload (je CMD: dword / Daten / JSON)
0x27F   1      CRC-8 über 0x000–0x27E [HW-USB: 2026-12-09]
```
- Read-Seite: 640-Byte-Ziel (`0x280`) in 64-Byte-Input-Reports `[SRC-WIN: exe | 0x46279a, 0x4627b7]`.
- Die App wertet von 0x000–0x003 nur den Status bei 0x001 aus. Gemessen (H1 geschlossen, `05` §6.2): Alle Antworten
  (Ping, 0x0B, 0x0C, 0x0D, 0x04) beginnen mit `CA 00 00 00`. Anders als bei BLE steht in 0x002 **kein** `~status`.
- Hinter der Nutzlast stehen Reste des Gerätepuffers: Beim Ping sind 0x20–0x27E ein Echo des Requests (0x43).
- **Keine Response-CRC-Prüfung** (Audit-2, H15): Alle 11 Aufrufe der CRC-Routine `fcn.00463910` gelten
  Request-Frames (Ergebnis landet jeweils in Request[0x47F]): `0x462afb, 0x462bdc, 0x462ddd, 0x462e6a,
  0x463037, 0x4631ce, 0x4632c6, 0x46342b, 0x46352a, 0x4636f2, 0x46388d` (r2 `aac; axt @ 0x463910`).
  Die Nutzlast einer 0x0C-Antwort ist 635 B ab +4, also 4 + 635 = 639 B. Byte 0x27F ist eine CRC-8 wie beim Request
  (H15 geschlossen, alle gemessenen Antworten korrekt `[HW-USB: 2026-12-09]`). Eine eigene Implementierung sollte sie prüfen.

## 2. Checksumme: CRC-8 (Poly 0x07, Init 0x00, MSB-first)

- Lookup-Table im Binary bei VA `0x1507fb0` (256 Bytes) `[SRC-WIN: exe | 0x46392b]`.
- Tabelle gegen Standard-CRC-8 (Poly 0x07) verifiziert: **identisch** (`work/crc8.bin`). ✔ Audit-2: unabhängig
  per `r2 -c 'p8 256 @ 0x1507fb0'` ausgelesen und gegen die generierte Tabelle sowie `BleCRC.Table_CRC8` verglichen.
  Katalogname **CRC-8/SMBUS** (poly 0x07, init 0x00, refin/refout false, xorout 0x00), Check(„123456789“) = `0xF4`.
- Berechnung über **1151 Bytes** (0x000–0x47E), Ergebnis an 0x47F `[SRC-WIN: exe | 0x462dd7–0x462de5]`.
- Der Ping-Frame (640×0x43) wird **nicht** geprüft (kein CRC-Feld).

Referenz-Implementierung (Python, ohne Tabelle):

```python
def crc8_ac(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc

# Request bauen:
frame = bytearray(1152)
frame[0] = 0xAC
frame[1] = cmd_id
# payload …
frame[1151] = crc8_ac(frame[:1151])
```

## 3. Command-Tabelle (verifizierte IDs)

| CMD | Name (aus Logs/Code) | Request-Payload | Response | Beleg |
|---|---|---|---|---|
| Ping (`0x43`-Frame) | Device-Detection | — | 30-Byte-Struct ab +4 (s. §4) | 0x462a00, Log „SN:%1,type:%2 ping failed." |
| `0x04` | Session schließen / Disconnect | — | wird gelesen, nicht ausgewertet; danach `hid_close` (`fcn.00462700`) | 0x462ac0 (0x462aed: dword 0x4AC; 0x462b44) via 0x429230 (Gerätestatus 0) |
| `0x06` | **Heartbeat / Online-Check** (H2 geschlossen, Audit-2) | — | Erfolg = irgendeine 640-B-Antwort, Status **nicht** geprüft (0x4638c7–0x4638d1) | 0x463850 (0x46387f: dword 0x6AC) via 0x429800 ← Überwachung `fcn.00429f60` @0x42a033/0x42a184. Bei Fehler: `msleep(100)`, zweiter Versuch, dann Log „SN:%1,type:%2 ping failed.“ / „ Device offline.“ |
| `0x0B` | Get file size | Dateiname ab +0xF | dword LE ab +4 = Größe; Log „Get file size failed." / „[INFO] file size: " | 0x462d10 (0x462e19: dword 0xBAC) |
| `0x0C` | Get file data (Chunk) | Dateiname ab +0xF (**identischer Frame bei jeder Wiederholung**, kein Offset, kein Seq: Das Gerät liefert sequenziell) | `min(rest, 635)` B Daten ab +4; Status wird **nicht** geprüft | 0x462d10 (0x46302a: `frame[1]=0x0C`; Schleife 0x463060–0x4630ce), Log „[ERR] sdumper2 file ack“ |
| `0x0D` | **Datei schließen** (neu, Audit-2, K15) | — (Payload genullt) | wird gelesen, nicht ausgewertet | 0x462d10: 0x4631be `dword 0xDAC`, CRC 0x4631ce, write 0x4631eb, read 0x4631ff. Wird nach **jedem** 0x0B/0x0C-Ablauf gesendet, auch nach Fehlern (alle Fehlerpfade springen nach 0x4631a5) |
| `0x1B` | Get record/file count | — | dword LE ab +4 | 0x463270 (0x4632b8: dword 0x1BAC); Timeout temporär 15 s |
| `0x1E` | Get large file start | Dateiname +0xF; **dword +0x23 = n** (Burst-Länge in 640-B-Paketen, n = 10; korrigiert Audit-2, K16) | Status @+1 (≠0 → „…ack code != ACKCMD_OK.“) + dword @+4 = Gesamtgröße | 0x463340 (0x463424: `frame[1]=0x1E`; n: 0x46337b `esi = arg`, 0x463418 `mov [frame+0x23], esi`; Aufrufer 0x463c4f `push 0xa`) |
| `0x1F` | Get large file data | gleicher Frame (nur CMD geändert), wiederholt | **n × 640 B** am Stück (Puffer `n·5·128`, 0x463391); 5-B-Header wird übersprungen, Daten ab +5, `min(rest, n·640−5)` B (0x4635d8–0x463632). Header-Inhalt nicht ausgewertet (H5) | 0x463340 (0x46351d: `frame[1]=0x1F`) |
| `0x20` | Get large file finish | — | Ack | 0x463340 (0x4636e5: `frame[1]=0x20`) |
| `0x21` | Get BranchCode | — | **JSON-Text** ab +4: `{"BranchCode": …}` | 0x462b70 (0x462bcc: dword 0x21AC) |
| … | Out-of-Scope: Live-/Streaming-Kommandos | — | — | Im Binary nicht identifiziert (Streaming läuft vermutlich über andere App „Checkme Browser (Live)"); offener Punkt A5 |

Anmerkung: Die Command-ID steht in **Frame[1]**. Mehrere Funktionen setzen sie als LE-Dword
(0x4AC, 0x6AC, 0xBAC, 0xDAC, 0x1BAC, 0x21AC), was `[AC xx 00 00 …]` entspricht
`[SRC-WIN: exe | 0x462aed, 0x46387f, 0x462e19, 0x4631be, 0x4632b8, 0x462bcc]`.

**Strukturelle Parallele zum BLE-Protokoll** (Audit-2): 0x0B/0x0C/0x0D (Größe/Daten/Schließen)
↔ BLE 3/4/5 (READ_START/CONTENT/END).

## 4. Ping-Response (30-Byte-Device-Info-Struct)

`[SRC-WIN: exe | 0x462a7a–0x462a9d]`: nach Response[1]==0 werden **30 Bytes ab Response[4]**
kopiert. Nutzung in `fcn.00429000` `[SRC-WIN: exe | 0x429031–0x429197]`:

| Struct-Offset | Inhalt | Beleg |
|---|---|---|
| +0x00 | Device-Type-Byte (Wertebereich ≥1, z. B. 5, 0x35=53) | Switch `sub eax,1` / `sub eax,4` 0x42906b–0x429076 |
| +0x01…+0x04 | ? (unbenutzt) | |
| +0x05…+0x14 | **Seriennummer** als NUL-terminierter ASCII-String (max. 16 B). Nur wenn sie **leer** ist (`strlen == 0`), schreibt die App einen Platzhalter hinein: Typ 1 → `"0000000"` (7), Typ 5 → `"000000"` (6), sonst `"00000000"` (8). Danach wird sie als SN-QString übernommen (Objekt +0x38, Log „SN:%1,type:%2 …“). H3 geschlossen, Audit-2 | strlen 0x429051–0x429069; Platzhalter 0x42906b–0x4290c1; QString 0x4290c4–0x4290ca |
| +0x15 | Version Minor → `%2` in „V%1.%2“ | 0x42917e (Objekt+0x25) |
| +0x16 | Version Major → `%1` | 0x429152 (Objekt+0x26) |
| +0x17…+0x1D | ? (nicht ausgewertet) | |

(Korrigiert Audit-2, K12: Die frühere Zeile „+0x25“ war ein **Objekt**-Offset. Das Struct beginnt bei Objekt+0x10,
also Objekt+0x25 = Struct+0x15.) Die 30 Bytes werden als 24 + 4 + 2 Bytes kopiert `[SRC-WIN: exe | 0x462a7a–0x462a99]`.

Gerätepräfix je Type: 5 → `HeartMate_`, 0x35 (53) → `Pulsebit_`, sonst `Checkme_`
`[SRC-WIN: exe | 0x42a950]`.

Modellname je Type (`fcn.0042a700`, Switch über 55 Fälle) `[SRC-WIN: exe | 0x42a705–0x42a8ab]`: 0 und 19 → „Checkme Pro“,
1 → „Checkme Lite HDMI“, 2 → „Checkme Pod“, 3 → „Checkme Plus“, 4 → „Bodimetrics“, 5 → „HeartMate“, 6 → „Checkme Lite USB“,
8 → „Checkme Pro A“, 9 → „Vetcorder“, 17 → „FDA(0X11)“, 18 → „Checkme Pro X“, 49 → „Checkme ECG“, 53 → „Pulsebit EX“.
**Typ 53 bekommt einen eigenen Download-Ablauf** (§5a) `[SRC-WIN: exe | 0x41c2d4, 0x422927]`. Ein Gerät mit Aufkleber
„Checkme Plus“ meldete Typ 53, SN `XXXXXXXXXX`, V2.2 `[HW-USB: 2026-12-09]`. BranchCode (CMD 0x21) wird separat an +0x3C gelegt `[SRC-WIN: exe | 0x429048]`.

## 5. Zustandsautomat: Auslesen gespeicherter EKG-Aufzeichnungen

Implementiert in `CheckmeProDownloadStrategy::virtual_44` `[SRC-WIN: exe | 0x463f90]`:

```mermaid
sequenceDiagram
    participant A as App
    participant D as Gerät
    Note over A,D: (Gerät bereits per Ping erkannt, Session offen)
    A->>D: [AC 1B] Get record count (Timeout 15 s)
    D-->>A: Status=0, Count (dword @+4)
    alt Count == 0
        A->>A: "Downloading error: get file count = 0" (Abbruch)
    end
    loop für jeden Record-Index i (progress: App merkt sich letzten Index this+0x18)
        A->>D: Dateiliste je Record (Qt-Signal): Listen-.dat-Dateien bzw. Record-Dateien "yyyyMMddHHmmss"
        loop je Datei
            A->>D: [AC 0B] Get file size (Name @+0xF)
            D-->>A: Status=0, size (dword @+4)
            loop bis size erreicht
                A->>D: [AC 0C] Get file data (identischer Frame)
                D-->>A: ≤635 Bytes @+4 (Status ungeprüft)
                A->>A: in Datei schreiben (min(rest, 635))
            end
            A->>D: [AC 0D] Datei schließen (immer, auch nach Fehler; Audit-2 K15)
            D-->>A: (ignoriert)
        end
    end
    loop je Datentyp-Bit (Geräte-Fähigkeitsmaske)
        A->>A: Parser je Typ (ecg/oxi/temp/slm/…) → SQLite + Rohdateien
    end
```

Holter-/große EKG-Dateien laufen über den „large file"-Pfad
`fcn.00463c20 → fcn.00463340` `[SRC-WIN: exe | 0x464b92]`:

```mermaid
sequenceDiagram
    participant A as App
    participant D as Gerät
    A->>A: Buffer = n×640 Bytes (n=10) allokieren
    A->>D: [AC 1E] Large start (Name @+0xF, n=10 @+0x23)
    D-->>A: Status=0 @+1, totalSize (dword @+4)
    loop bis totalSize erreicht (Schritt: min(rest, n×640−5))
        A->>D: [AC 1F] Large data
        D-->>A: n×640 B am Stück: 5-Byte-Header + Daten (ab +5 in Datei schreiben)
    end
    A->>D: [AC 20] Finish
    D-->>A: Ack
```

**27-Byte-Datensätze, korrigiert Audit-2, K17:** `fcn.00467*` (`CheckmeProSyncStrategy`) liest eine Datei
in **27-Byte-Records** (`QIODevice::read(buf, 0x1B)` `[SRC-WIN: exe | 0x467574–0x467582]`, Stride 0x1B
`[SRC-WIN: exe | 0x4675bb, 0x467641, 0x467a46]`). Die frühere Deutung „Sync-State 16 B + 8 B + 2 B + 1 B“ war
falsch: Das ist nur die Folge, in der der Compiler ein 27-B-Struct kopiert
(`movq [+0x10]`, `mov word [+0x18]`, `mov byte [+0x1a]` nach einem 16-B-Block, `[SRC-WIN: exe | 0x4675d7–0x4675e7]`).
27 B ist genau die Größe von **`UserInfo`** aus `usr.dat` (Android `CheckmeBleResponse.UserList`,
`id u8, name[16], icon, sex, year u16, month, day, weight u16/10, height u16` = 27 B,
`[SRC-AND: com/lepu/blepro/ble/cmd/CheckmeBleResponse.java:2751–2790, 2876–2895]`, Layout in `04` §2).
In `fcn.00468710` vergleicht die App die User-ID eines Records mit dieser Liste (Schleife mit `add edx, 0x1b`,
`[SRC-WIN: exe | 0x468826–0x46883c]`) und baut danach den Record-Dateinamen über
`sprintf("%04d%02d%02d%02d%02d%02d", Jahr u16, Mon, Tag, Std, Min, Sek)` (String @`0x1508330`) und prüft
mit `QFile::exists`, ob die Datei schon vorhanden ist `[SRC-WIN: exe | 0x468847–0x4688b5]`.
`[HYPOTHESE]` Die gelesene Datei ist `usr.dat` oder `xusr.dat` (Strings vorhanden; der Dateiname wird
über `fcn.00409470` zusammengesetzt und ist statisch nicht aufgelöst).

## 5a. Zustandsautomat für Gerätetyp 53 (`PulsebitDownloadStrategy`), per Hardware bestätigt

vtable 0x01508284, Einstieg 0x4669d0 → `fcn.00466a40` `[SRC-WIN: exe | 0x4669d0, 0x466a40]` (Details und Belege: `05` §6.3).

```mermaid
sequenceDiagram
    participant A as App
    participant D as Gerät (Typ 53)
    A->>D: Ping 640×0x43
    D-->>A: CA 00 00 00 + Struct (Typ 53)
    A->>D: [AC 0B] "1dlc.dat"
    D-->>A: size (n×17 B)
    loop bis size erreicht
        A->>D: [AC 0C] "1dlc.dat"
        D-->>A: ≤635 B @+4
    end
    A->>D: [AC 0D]
    loop je 17-B-DlcRecord (nicht schon in der DB)
        A->>D: [AC 0B/0C…/0D] "yyyyMMddHHmmss"
        D-->>A: EcgFile (44-B-Header, `04` §3a)
    end
    A->>D: [AC 04] Session schließen
```

Kein 0x1B-Count, keine `usr.dat`. Das Gerät verlässt nach der Sitzung den USB-Modus (`05` §6.5, H23). Deshalb alle Dateien
in **einer** offenen Verbindung holen.

## 6. Fehlerbehandlung & Retries

- **Keine Retries** im analysierten Code: Write/Read-Fehler → bool false → Abbruch
  des aktuellen Downloads mit Fehler-Message („Get file data ack failed.",
  „Get file data send failed.", „get large data send failed.") `[SRC-WIN: exe | 0x1507e80–0x1507f80]`.
- Read-Timeout-Handling: `hid_read_timeout` ≤ 0 Bytes → Abbruch `[SRC-WIN: exe | 0x4627c7]`.
- Status ≠ 0 in Start-Ack → Abbruch („ACKCMD_OK“-Check) `[SRC-WIN: exe | 0x4634b5–0x4636b6]`.
- 0x0B: Bleibt die Antwort aus, folgt „[ERR] sdumper2 fail to get file size“ / „Get file size failed.“. Bei Status ≠ 0 setzt die App die Größe auf 0 (`cmove`) und überspringt den Download ohne Fehlermeldung (`jle 0x46319e`) `[SRC-WIN: exe | 0x462ea8–0x462ebc, 0x462ee7–0x462f13, 0x462f65–0x462f67]`.
  In **Datenantworten** (0x0C, 0x1F) prüft die App den Status **nicht**. Nach 0x0B/0x0C folgt immer 0x0D.
- Heartbeat 0x06: ein Wiederholversuch nach 100 ms, danach „Device offline.“ (H2, §3).
- `[HYPOTHESE]` Fragmentierung: nicht nötig — Protokoll Fixed-Size-Frames; der
  64-Byte-Chunking macht der Transport-Layer (§02).

## 8. Abgleich Windows-AC-Protokoll vs. BLE-Protokoll (ViHealth)

Die Windows-App und die ViHealth-App sprechen **verschiedene Draht-Framings auf
demselben Datensatz-Konzepten**:

| Konzept | Windows (USB-HID) | BLE (ViHealth) |
|---|---|---|
| Magic | `0xAC` in Frame[0], CMD in Frame[1]; Response: Status in [1] | Request `[0xAA][cmd][~cmd]`, Response `[0x55][status][~status]` (korrigiert Audit-2, K1) |
| Frame-Größe | fix 640/1152 B | variabel (ATT-MTU-abhängig), `len`-Feld |
| CRC-8 | poly 0x07, init 0, über 1151 B @ Frame[0x47F] | **identisch** (`BleCRC.calCRC8` über `len−1` B am Frame-Ende) |
| Geräteinfo | Ping 640×0x43 (30-B-Struct) + CMD 0x21 JSON BranchCode | CMD 20 `INFO` → **eine** JSON mit allen Feldern (inkl. SN, BranchCode) |
| Datei lesen | CMD 0x0B (Größe) + 0x0C (640-B-Blöcke à 635 B Daten) + **0x0D (Schließen)** | CMD 3 `READ_START` (Antwort = Größe) + 4 `READ_CONTENT` (seqNo) + 5 `READ_END` |
| Aufzeichnungsliste | CMD 0x1B (Count) + Listen-/Record-Dateien | `usr.dat` → je User/Typ Listen-Datei (`ecg.dat`, `<id>dlc.dat`, …) → Record-Namen (korrigiert Audit-2, K3) |
| Große Dateien (Holter) | CMD 0x1E/0x1F/0x20 (Blöcke, 5-B-Header) | gleiche READ_START/CONTENT/END-Schleife |
| Record-Dateien | Wellenform-Datei `yyyyMMddHHmmss` (`sprintf` @0x468868) | Wellenform-Datei `yyyyMMddHHmmss` (`recordName`), **gleiches** Namensschema; `1dlc.dat` = Daily-Check-Liste von User 1 in beiden Apps |
| Benutzerliste | 27-B-Records (`fcn.004674b0`) | `usr.dat`, 27-B-`UserInfo` |

**Implikation:** Eine plattformübergreifende Implementierung braucht **zwei Framing-Adapter**
(HID-AC und BLE-0xAA) über einer gemeinsamen Schicht aus (a) CRC-8, (b) JSON-DeviceInfo-Parser,
(c) Record-Datei-Parsern (`docs/04`). Beide sind aus der statischen Analyse vollständig belegt.
