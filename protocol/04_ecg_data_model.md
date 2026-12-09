# 04 · EKG-Datenmodell (Geräte-/Dateiformate)

**Update:** Android-Parser (`com.lepu.blepro`) dekodieren die Inhalte jetzt vollständig.

**Stand: Audit-Runde 2.** Header-Layouts unabhängig bestätigt ✔. Korrekturen: K3 (`1dlc.dat`), K5 (kein
2-B-Header in `dlc.dat`), K6 (mV/LSB-Konstante). **Neu:** Abtastrate der gespeicherten Samples = **250 Hz**
(H12 geschlossen), Dateiname der Wellenformdatei, `usr.dat`-Layout, Filterbefund.

> **Kurzrezept EKG lesen (Checkme Pro):** `ecg.dat` (oder `<userId>dlc.dat`) laden → 10-B-/17-B-Records →
> `recordName = yyyyMMddHHmmss` → Datei mit genau diesem Namen laden → `EcgFile` (§3) →
> `samples = int16 LE` ab `21 + hrsDataSize` → `mV = raw × 4033 / 3145632` → **250 Hz**, Ableitung laut `measureMode`.
>
> **Gerätetyp 53 (Pulsebit EX; auch ein Gerät mit Aufkleber „Checkme Plus“, `05` §6):** nur `1dlc.dat` (17-B-Records) →
> `yyyyMMddHHmmss` → `EcgFile` mit **44-B-Header** (§3a), Samples ab `44 + hrsDataSize`, sonst gleich.
> Per Hardware bestätigt `[HW-USB: 2026-12-09]`; per BLE byte-identisch `[HW-BLE: 2026-12-09]`.
Belege: `[SRC-AND: <Datei>:<Zeile>]` (jadx-Quellen in `work/vihealth_src/sources/`) und
`[SRC-WIN: exe | <VA>]` (Windows, unverändert gültig).

## 1. Dateien auf dem Gerät (geräte-/benutzerbezogen)

Typ → Dateiname `[SRC-AND: CheckmeBleInterface.java:469–516 (getFileList(type,userId)), 181–212 (Rückzuordnung)]`:

| Datei | ListType | Besitzer |
|---|---|---|
| `1dlc.dat` | 0 | = `<usersId>dlc.dat` für **User 1** (Daily-Check-Liste). Nur der fest verdrahtete Default von `mo33getFileList()` `[SRC-AND: CheckmeBleInterface.java:313–326]`, **kein** Master-Index (korrigiert Audit-2, K3). Gleicher String in der Windows-App @0x1106cb4 |
| `ecg.dat` | 1 | geteilt |
| `oxi.dat` | 2 | geteilt |
| `tmp.dat` | 5 | geteilt |
| `usr.dat` | 8 | geteilt |
| `slm.dat` | 6 | geteilt |
| `<usersId>nibp.dat` | 3 | pro Benutzer |
| `<usersId>bpcal.dat` | 9 | pro Benutzer |
| `<usersId>dlc.dat` | 0 | pro Benutzer |
| `<usersId>ped.dat` | 7 | pro Benutzer |
| `<usersId>glu.dat` | 4 | pro Benutzer |

**Record-Dateien (Wellenform):** Jede Datei heißt wie der `recordName` ihres Listeneintrags, also
**`yyyyMMddHHmmss` (14 Ziffern, ohne Endung)**, z. B. `20240131154502`
`[SRC-AND: CheckmeBleResponse.java:1278–1300; StringUtilsKt.java:13–15; CheckmeProBleFileDownloaderImpl.java:117–158]`.
Die Windows-App benutzt dasselbe Schema: `sprintf("%04d%02d%02d%02d%02d%02d")` `[SRC-WIN: exe | 0x468868]`.
Die Zeit ist **lokale Gerätezeit ohne Zeitzone**. `DateUtil.getSecondTimestamp` interpretiert sie in der
Zeitzone des Hosts `[SRC-AND: com/lepu/blepro/utils/DateUtil.java:97–104]`. Das Gerät stellt die App
mit `SetTIME` auf die Host-Lokalzeit (`01` §5).

Windows-seitig existieren zusätzlich `dev.dat`, `devi.dat`, `xusr.dat`, `rec.dat`, `spc.dat`,
`oxi_T.dat` `[SRC-WIN: Strings 0x110258c/0x11059b4/0x1106778]`.

Windows-Capability-Masken je Device-Type (Fähigkeits-Bits): Type 0→0x14DF, 1→0x13, 2→0x7F,
5→0x200, 6→0x13, 7→0x7F, 8→0x3F, 9→0x7F, 18→0x7F, 19→0x6107, 49→0x1, 53→0x10, 54→0x800,
default→alle `[SRC-WIN: exe | 0x42a5c0]`.

## 2. Listen-/Index-Dateien (Record-Streams)

### `ecg.dat` (EcgList, 10-Byte-Records) — identisch zur Windows-Analyse

`[SRC-AND: CheckmeBleResponse.java:1230–1360]` ↔ `[SRC-WIN: exe | 0x4651c0]`

```
Offset  Länge  Inhalt
0       2      Jahr (u16 LE)
2       1      Monat
3       1      Tag
4       1      Stunde
5       1      Minute
6       1      Sekunde
7       1      measureMode (siehe §5)
8       1      result (ECG-Analyse-Ergebnis → CheckmeEcgDiagnosis)
9       1      voice (1 = begleitende .wav-Aufnahme)
```
`recordName` = `yyyyMMddHHmmss` aus den Zeitfeldern; `timestamp` = Unix-Sekunden.

### `oxi.dat` (OxyList, 12-Byte-Records)

`[SRC-AND: CheckmeBleResponse.java:1681–1750]`

```
0–6     Jahr(u16 LE), Monat, Tag, Std, Min, Sek
7       1  measureMode (0=Internal, 1=External)
8       1  SpO2
9       1  PR (Puls)
10      1  PI × 10
11      1  result
```

### `dlc.dat` (Daily-Check, DlcList/DlcRecord, 17-Byte-Records)

`[SRC-AND: CheckmeBleResponse.java:661–760]`. **Korrigiert Audit-2, K5:** `DlcList` zerlegt die Datei **ab Offset 0**
in 17-B-Records, ohne Header `[SRC-AND: CheckmeBleResponse.java:666–677]`. Das Präfix `00 00`, das
`CkProDailyCheckParser.isDailyCheckEcg()` prüft `[SRC-AND: com/viatom/lpble/data/CkProDailyCheckParser.java:26–29, 59–68]`,
gehört zu einem **app-internen Container**: `[u16 LE Marker][DlcRecord 17 B][EcgFile]`. Die App baut ihn nach dem
Download selbst zusammen (`int2Bytes(…) ⧺ dlcRecord.bytes ⧺ ecgFile.bytes`, `[SRC-AND-SMALI: smali_classes2/com/viatom/vihealth/home/viewmodel/CkProMainViewModel.smali:808–836]`),
und `EcgDetailActivity` liest ihn für App-Gerätetyp 77 `[SRC-AND: com/viatom/vihealth/history/ecg/EcgDetailActivity.java:441–447]`.
Auf dem Gerät gibt es diesen Container **nicht**.

DlcRecord (17 B, ab Offset 0 jedes Records):

```
0–6     Jahr(u16 LE), Monat, Tag, Std, Min, Sek
7–8     hr (u16 LE)
9       ecgResult
10      spo2
11      pi × 10
12      spo2Result
13      dia-Code (0 → bpi=100, sys=255, dia=255; 255 → alle 255)
14      sys
15      bpiResult
16      voice
```

**Zielgerät (Checkme Plus, Typ 53), per Hardware geprüft** `[HW-BLE: 2026-12-09]` (`05` §8): Der Pulsebit-Parser liest nur Zeit (0–6),
`hr` (7–8) und **Byte 15 = `user`** `[SRC-AND: com/lepu/blepro/ble/cmd/PulsebitBleResponse.java:605–614]`. Gemessen:
Byte 15 = **0** im Ein-Benutzer-Betrieb, **1** = Benutzer „A“ und **2** = Benutzer „B“ im Zwei-Benutzer-Betrieb (wie in der Geräteliste angezeigt).
Alle Benutzer stehen in **derselben** `1dlc.dat` (laut Bedienungsanleitung bis zu 100 Aufzeichnungen, also höchstens 1700 B). `2dlc.dat`–`4dlc.dat` gibt es auch im Zwei-Benutzer-Betrieb nicht.
Die Bytes 9–14 liest der Pulsebit-Parser nicht. Beobachtet: Byte 9 = 0 bei allen „Regular“-Aufnahmen und **1 bei „Poor Signal“**
(vermutlich Kurzbefund 0 = ok / 1 = auffällig bzw. nicht auswertbar, H24). `hr` (Byte 7–8) ist dann 0. Byte 10 und 13 zeigen gelegentlich
wechselnde Werte (0x2C; 0xBD/0xBD; 0xFD/0x02), vermutlich Speicherreste (H24). Byte 14 war bisher immer 0xFF.

Zu jedem DlcRecord gibt es eine EKG-Wellenformdatei mit Namen `recordName` (`yyyyMMddHHmmss`). Die App
lädt sie genauso wie die Records aus `ecg.dat` `[SRC-AND: CheckmeProBleFileDownloaderImpl.java:385–404, 177–222]`.

### `usr.dat` (UserList/UserInfo, 27-Byte-Records), neu in Audit-2

**Zielgerät** `[HW-BLE: 2026-12-09]`: 108 B = **4 feste Plätze** (id 1–4, Name „A“–„D“), Geburtsdatum 0, Gewichtsfeld 65, Größe 170.
Die Datei ändert sich beim Umschalten in den Zwei-Benutzer-Betrieb nicht. Das Gerät fragt keine persönlichen Daten ab.
Ob das Gewichtsfeld beim Zielgerät kg (65) oder kg × 10 (6,5) bedeutet, ist offen (H25). Die Zuordnung zu den Aufnahmen
läuft über `user` (Byte 15) im DlcRecord, nicht über eigene Listen pro Benutzer.

`[SRC-AND: CheckmeBleResponse.java:2751–2790 (UserInfo), 2876–2895 (UserList, length/27)]`. Die Windows-App
liest ebenfalls 27-B-Records (`03` §5, K17).

```
Offset  Länge  Inhalt
0       1      id (u8) — Benutzer-ID; Präfix der Benutzerdateien (<id>dlc.dat, <id>nibp.dat, …)
1       16     name (ASCII/UTF-8, getrimmt)
17      1      icon
18      1      sex
19      2      Geburtsjahr (u16 LE)
21      1      Geburtsmonat
22      1      Geburtstag
23      2      weight (u16 LE) / 10.0  [kg]
25      2      height (u16 LE)        [cm]
```

Weitere Listen (`BpList`, `BpcalList`, `GluList`, `PedList`) analog dekodiert im
`CheckmeBleResponse` — Layouts aus `com/lepu/blepro/ble/cmd/CheckmeBleResponse.java` entnehmen.

> Windows-Abweichung: Die Windows-App liest dieselben `ecg.dat`-Streams als 10-Byte-Records
> und nutzt Bytes 7/9 nicht semantisch (`[HYPOTHESE]` dort: measureMode/result ungelesen).
> Die Android-Felder 7/8/9 (measureMode/result/voice) sind der Primär-Quellcode —
> für die Windows-Dateien identisch interpretieren `[HYPOTHESE→AUDIT]`.

## 3. ECG-Waveform-Datei (`<recordName>`-bezogene Datei) — **vollständig dekodiert**

`CheckmeBleResponse.EcgFile` `[SRC-AND: CheckmeBleResponse.java:921–1060]`:

```
Offset  Länge  Inhalt
0       2      hrsDataSize (u16 LE); recordingTime = hrsDataSize / 2 [Sekunden]
2       4      waveDataSize (u32 LE)
6       2      hr (u16 LE)
8       2      st (i16 LE) / 100.0
10      2      qrs (u16 LE)
12      2      pvcs (u16 LE)
14      2      qtc (u16 LE)
16      1      result → CheckmeEcgDiagnosis
17      1      measureMode
18      1      filterMode
19      2      qt (u16 LE)
21      N      hrsData: HR-Serie, u16-LE-Paare (N = hrsDataSize)
21+N    M      waveData: ECG-Samples, int16 LE (M = waveDataSize)
```

- **Sample-Endianness:** `toSignedShort(b[i], b[i+1]) = (b[i] & 0xFF) | ((b[i+1] & 0xFF) << 8)`
  → **little-endian int16** `[SRC-AND: ByteUtils.java:81–83]`.
- **Skalierung ADC→mV:** `wFs[i] = waveShortData[i] * 4033 / 3145632.0f`
  → **1 LSB = 0,00128210 mV ≈ 1/779,97** `[SRC-AND: CheckmeBleResponse.java:1000–1004]`
  (korrigiert Audit-2, K6; vorher fälschlich 0,0012815 / 780,3). Der Wert stimmt exakt mit
  `WaveEcgView.standard1mV = 0.0012820953` für Modell 91 überein `[SRC-AND: com/lepu/utilpro/view/WaveEcgView.java:89–91]`.
- **Abtastrate der gespeicherten Samples: 250 Hz** (H12 geschlossen, Audit-2). Beim Speichern eines
  heruntergeladenen Checkme-Pro-EKGs schreibt die App `EcgFile.getWaveShortData()` (**nicht** interpoliert)
  mit dem Header `EX_ECG_TXT_BUFFER = "F-0-01,250,II,779.97,"` als Text
  `[SRC-AND: com/viatom/baselib/a.java:13; SRC-AND-SMALI: CkProMainViewModel.smali:840–844 (Daily Check), 1478, 1772 (ECG_TYPE)]`.
  Die Detailansicht liest Feld 1 dieses Headers als Abtastrate `[SRC-AND: com/viatom/vihealth/history/ecg/EcgDetailActivity$setChart$1$1.java:98–117]`
  und den Text über `p269z7.b.h()/b()` `[SRC-AND: p269z7/b.java:47–57, 175–233]`.
  Header-Felder: `F-0-01` (Formatkennung), `250` (Hz), `II` (Ableitungsbezeichnung), `779.97` (LSB pro mV = 3145632/4033).
- `waveDecompress` = 2×-Interpolation (Zwischenwerte als Mittelwert der Nachbarn)
  `[SRC-AND: CheckmeBleResponse.java:988–997]` → **500 Hz nur für die Anzeige**. Daher steht in
  `WaveEcgView` für Modell 91 `HZ = 500`. Zum Speichern benutzt die App das nicht.
- Dauer: `recordingTime = hrsDataSize / 2` s. Plausibilitätscheck: `waveDataSize / 2 / 250 ≈ recordingTime`.
  An einer echten Pulsebit-Datei bestätigt: 7501 Samples / 250 = 30,0 s = 60/2 `[HW-USB: 2026-12-09]` (§3a, A31).
  Alle 11 Aufnahmen des Zielgeräts haben **Nenndauer × 250 + 1** Samples (30 s → 7501).
- **Aufnahmedauer am Zielgerät einstellbar: 30 s, 60 s oder 5 min**; 5 min nur mit Kabel-Elektroden (measureMode 3/4).
  Quelle: Angabe des Eigentümers aus dem Gerätemenü (2026-12-09). Nur 30 s ist per Hardware belegt. 60 s und 5 min sind offen (H26).
  Ein Leseprogramm darf daher keine feste Länge annehmen und muss die Dauer aus `hrsDataSize` und `waveDataSize` lesen.
- **Kanäle:** 1 Kanal. Die Ableitung ergibt sich aus `measureMode` (§5). Die App schreibt pauschal „II“ in den Header.

## 3a. ECG-Waveform-Datei, Pulsebit-Variante (Gerätetyp 53), per Hardware bestätigt

`PulsebitBleResponse.EcgFile` `[SRC-AND: com/lepu/blepro/ble/cmd/PulsebitBleResponse.java:260–338]`, an einer echten Datei
geprüft (15106 B = 44 + 60 + 15002) `[HW-USB: 2026-12-09]`:

```
Offset  Länge  Inhalt
0       2      hrsDataSize (u16 LE); recordingTime = hrsDataSize / 2 [s]
2       4      waveDataSize (u32 LE)
6       2      hr (u16 LE)
8       2      st (i16 LE) / 100.0
10      2      qrs (u16 LE)
12      2      pvcs (u16 LE)
14      2      qtc (u16 LE)
16      4      result (u32) → ExEcgDiagnosis (Bits: H22)
20      1      measureMode (Elektroden/Ableitung, Tabelle unten; per Hardware belegt)
21      1      filterMode
22      2      qt (u16 LE)
24      20     ? (nicht ausgewertet; in der Testdatei 0)
44      N      hrsData: HR-Serie, u16 LE (N = hrsDataSize)
44+N    M      waveData: int16 LE (M = waveDataSize)
```

- Skalierung wie §3: `wFs = raw × 4033 / 3145632` `[SRC-AND: PulsebitBleResponse.java:336]`; 2×-Interpolation nur für die Anzeige
  `[SRC-AND: PulsebitBleResponse.java:321–332]`.
- **250 Hz** gemessen: 7501 Samples = 30,0 s = `hrsDataSize/2`. Die Herzfrequenz aus den R-Zacken stimmt bei 250 Hz mit
  dem Header-`hr` überein `[HW-USB: 2026-12-09]`.
- **`measureMode` (Byte 20)** am Zielgerät per Hardware belegt (`05` §9, H21 geschlossen). Ableitungsnamen und Bilder aus dem App-Bericht
  `[SRC-AND: com/viatom/vihealth/history/ecg/EcgNewReportActivity.java:241–272]`, Bilder `res/mipmap-mdpi/ex_mode_1…6.webp`:

  | Wert | Elektroden | Anlage | Ableitung (App-Text) |
  |---|---|---|---|
  | 1 | intern | Gerät zwischen beiden Händen (linke Handfläche, rechter Daumen) | Lead I |
  | 2 | intern | linkes Knie + rechter Daumen | Lead II |
  | 5 | intern | Bauch + rechter Daumen | Lead II |
  | 6 | intern | unter der linken Brust + rechter Daumen | Chest Lead |
  | 3 | Kabel | Elektroden an beiden Handgelenken | Lead I |
  | 4 | Kabel | rechts unter dem Schlüsselbein + links unten am Brustkorb | Lead II |

  Das Gerät speichert also die **genaue Anlagevariante**, nicht nur „intern/Kabel“. Für den Bericht reicht die Tabelle:
  Ableitung = Spalte 4, Elektroden = Spalte 2. Die Kabelaufnahmen hatten deutlich größere Ausschläge (bis +2,0 mV).
- **`result` (Bytes 16–19) = Befund des Geräts**, u32 LE als Bitmaske `[SRC-AND: com/lepu/blepro/ble/data/ExEcgDiagnosis.java:194–253]`,
  Texte aus `getResultMess()` `[SRC-AND: ExEcgDiagnosis.java:44–80]`:

  | Wert / Bit | Bedeutung (App-Text) |
  |---|---|
  | `0x00000000` | Regular ECG Rhythm |
  | `0xFFFFFFFF` | Unable to analyze (Poor Signal), keine weiteren Bits |
  | Bit 0 (0x1) | Fast Heart Rate |
  | Bit 1 (0x2) | Slow Heart Rate |
  | Bit 2 (0x4) | Irregular ECG Rhythm |
  | Bit 3 (0x8) | Possible ventricular premature beats |
  | Bit 4 (0x10) | Possible heart pause |
  | Bit 5 (0x20) | Possible Atrial fibrillation |
  | Bit 6 (0x40) | Wide QRS duration |
  | Bit 7 (0x80) | QTc is prolonged |
  | Bit 8 (0x100) | QTc is short |
  | Bit 9 (0x200) | ST segment elevation |
  | Bit 10 (0x400) | ST segment depression |

  Per Hardware belegt `[HW-BLE: 2026-12-09]` (`05` §10): `0x00000000` (9 Aufnahmen, Geräteanzeige „Regular“) und `0xFFFFFFFF`
  (Bewegungsartefakt, Geräteanzeige **„Poor Signal“**). Bei `0xFFFFFFFF` sind `hr`, `qrs`, `qt`, `qtc`, `st` = 0; `pvcs` war 1. Die HR-Serie
  enthält trotzdem Werte. Für den Bericht: Messwerte bei Poor Signal nicht anzeigen. Die Einzelbits (Fast HR usw.) sind nur statisch belegt.
- Die HR-Serie beginnt mit einem Einschwingteil (`0xFFFF`, dann Nullen), danach folgen Werte pro 1 s.
- Anzeige: Der exakte BLE-Name „Pulsebit“ ergibt Modell **9** (`MODEL_PULSEBITEX = 9`; Namensvergleich → Index 33 → `return 9`
  `[SRC-AND: com/lepu/blepro/objs/Bluetooth.java:223, 488, 1229, 1308–1309]`). `WaveEcgView` führt Modell 9 in derselben Gruppe
  wie Modell 91: 0,0012820953 mV/LSB, 500 Hz Anzeige nach 2×-Interpolation (Tabelle unten). Das passt zur Messung.

### Anzeige-Skalierung je Device-Type (`WaveEcgView`)

`[SRC-AND: com/lepu/utilpro/view/WaveEcgView.java:78–101]` — `standard1mV` (mV pro LSB) und Abtastrate:

| Device-Types (Modell-Bytes) | mV/LSB | Hz |
|---|---|---|
| 7, 184, 127, 145–148, 16, 73, 8, 74, 75, 33, 149, 168, 165, 77 | 0,0024672218 (≈1/405,3) | 125 |
| 19, 192, 138, 32, 177, 178, 52 | 0,003098 (≈1/322,8) | 125 |
| 9, 76, 56, 161, **91**, 183 | 0,0012820953 (=1/779,97) | 500 (**Anzeige** nach 2×-Interpolation; gespeichert 250 Hz, s. o.) |
| 43, 194, 92, 102 | 0,003030303 (=1/330) | 150 |
| 95, 176, 152, 96, 151 | 0,0024414062 (=1/409,6) | 250 |
| default | 0,0024672218 | 125 |

> Die Spalte „Hz“ ist die Anzeige-Rate der Live-/Wave-View. Für die gespeicherte Checkme-Pro-Datei gelten 250 Hz.
> Diese Tabelle schließt die Windows-Hypothesen **H7/D1** für die BLE-Familien.
> Für den Windows-USB-Pfad gilt der gleiche Device-Type-Byte-Raum (Windows-Masken §1
> und die `Checkme_`-Typlogik `[SRC-WIN: 0x42a950]`) — `[HYPOTHESE]` identische Zuordnung,
> per Hardware-Test gegenzuprüfen.

## 4. Delta-Kompression der Waveform (Er2/RT-Familien)

`[SRC-AND: com/lepu/blepro/utils/DataConvert.java:unCompressAlgECG]` — State-Machine über
die Byte-Stream der Wave-Daten:

| Byte | Bedeutung |
|---|---|
| `0x80` | Escape: nächstes Byte = High-Byte eines vollen int16 (Interpretation: `(b<<8) + last`) |
| `0x7F` | Positive Delta: `last += (next & 0xFF) + 127` |
| `0x81` | Negative Delta: `last -= (next & 0xFF) + 127` |
| sonst  | `last += (signed) b` |

Wird u. a. von `getEr2ShortArray` genutzt; auch `DataConvert.toShortArray`
(**big-endian** int16, `[SRC-AND: DataConvert.java:202–211]`) existiert für andere
Familien. Für die Checkme-`EcgFile` gilt §3 (little-endian, unkomprimiert).

## 5. measureMode (Ableitungen)

`[SRC-AND: CheckmeLeBleResponse.getModeMess:1399–1416]`:

| Code | ECG (`type 0`) | SpO2 (`type 1`) |
|---|---|---|
| 0 | — | Internal |
| 1 | Internal Lead I | External |
| 2 | Internal Lead II | — |
| 3 | External Lead I | — |
| 4 | External Lead II | — |

→ konsistent mit den Windows-UI-Strings „MODE I/II", „LEAD I/II", „External" `[SRC-WIN: 0x11025a8]`.

## 6. Metadaten (Device-Info JSON, CMD 20)

Felder: `Region, Model, HardwareVer, SoftwareVer, LanguageVer, CurLanguage, SN, FileVer,
SPCPVer, BranchCode, Application` `[SRC-AND: CheckmeBleResponse.java:494–540]` — deckt die
Windows-`tb_device`-Spalten ab (SN, hw/app/language/agreement/branchcode)
`[SRC-WIN: db_checkme_ddl.sql:1–15]`.

## 7. Sprachunabhängiges Schema

`docs/schemas/ecg_recording.schema.json` — enthält jetzt die BLE-Framings, EcgFile-Layout,
Skalierungsfaktoren und Record-Streams (10/12/17 B).

## 8. Filterung (präzisiert Audit-2, H13)

- **Gespeicherte und exportierte Daten sind ungefiltert:** Gespeichert wird `getWaveShortData()`, also Roh-int16
  (§3). Einen Filteraufruf gibt es dazwischen nicht `[SRC-AND-SMALI: CkProMainViewModel.smali:840–844]`.
- `filterMode` (Byte 18 im EcgFile) ist der **vom Gerät** gespeicherte Filtermodus (Bedeutung der Werte
  statisch nicht dekodiert). Für die Rohdaten-Pipeline spielt er keine Rolle.
- Filter in der App wirken nur bei der **Anzeige**, über native JNI-Bibliotheken in `config.armeabi_v7a.apk`:

  | Bibliothek | JNI-Exporte |
  |---|---|
  | `libfastecgfilterandroid.so` | `Java_com_lepu_utilpro_EcgTools_shortFilterCpu/Gpu`, `…_uncompressEcgData` `[SRC-AND: com/lepu/utilpro/EcgTools.java:12–33]` |
  | `liboffline-lib.so` | `Java_com_lepu_utilpro_AlgorithmUtil_shortFilter` |
  | `libonline-lib.so` | `Java_com_lepu_utilpro_AlgorithmUtil_filter` |

  (Exporte ermittelt mit `unzip -p work/xapk/config.armeabi_v7a.apk lib/armeabi-v7a/<lib>.so | strings | grep ^Java_`.)
  Die Koeffizienten (Hoch-, Tief- und Notch-Pass) stecken im ARM-Code und sind **nicht** dekodiert (offen, D3/H13).
  Für eine Desktop-Anzeige eigene Standardfilter verwenden (z. B. 0,5–40 Hz plus 50/60-Hz-Notch).
  Diese Filter sind **nicht** gleich denen der Vendor-App.
