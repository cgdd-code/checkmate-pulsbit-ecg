# 06 · Wissensstand für die Implementierung und Lückenanalyse

**Stand: 2026-12-09**, nach den Hardware-Tests (USB `05` §6, BLE `05` §7, Mehrbenutzer `05` §8).
Gilt für das **Zielgerät Checkme Plus** (ASIN B0BBRGNNLH, USB-Gerätetyp 53, BLE-Name „Pulsebit ####“, siehe `00` „Zielgerät“).
Ziel ist ein Programm für Windows und macOS, das über USB und/oder BLE ausliest (Ein- und Zwei-Benutzer-Betrieb),
die Aufnahmen verwaltet, visualisiert, Rohdaten und PDF-Arztberichte exportiert und später eine automatische Befundung aufnehmen kann.

## 1. Gesicherter Wissensstand (alles am Zielgerät gemessen)

| Baustein | Stand | Fundstelle |
|---|---|---|
| Geräteerkennung USB | HID, VID 0xC25A / PID 0x330E, Report 64 B ohne Report-ID (Write 65 B mit 0x00 vorne) | `02` §1, `05` §6.1 |
| Geräteerkennung BLE | Name beginnt mit „Pulsebit“ (Werbung ohne Service-UUID), kein Pairing | `01` §4/§8, `05` §7 |
| Protokoll USB | Ping 640×0x43, AC-Frames 1152 B mit CRC-8, Antworten 640 B `CA 00 00 00 … CRC` | `03` §1/§4/§5a |
| Protokoll BLE | `AA`/`55`-Frames, INFO (JSON), READ_START (u32-Größe) / READ_CONTENT (≤ 512 B, seq) / READ_END | `01` §5/§6, `05` §7 |
| Fehler „Datei fehlt“ | USB: Status ≠ 0 bei 0x0B; BLE: Status 1, Nutzlast `09 00 00 00` | `05` §8 |
| Ablauf | `1dlc.dat` → je 17-B-Record die Datei `yyyyMMddHHmmss` | `03` §5a, `04` §2 |
| Benutzer | Alle Benutzer in `1dlc.dat`, Byte 15 = 0 (Einzelbetrieb) / 1 (A) / 2 (B). Namen A–D aus `usr.dat` | `04` §2, `05` §8 |
| Wellenformdatei | 44-B-Header (HR, QRS, QT, QTc, ST, PVCs, Befundbits), HR-Serie, int16 LE, **250 Hz**, `mV = raw × 4033/3145632`, Aufnahmen bisher 30 s | `04` §3a |
| Gerätebefund | `result`-Bitmaske, 11 Befundtexte (statisch dekodiert) | `04` §3a |
| Transportgleichheit | USB- und BLE-Download byte-identisch | `05` §7 |
| Geräteidentität | SN, Modell, Firmware aus INFO-JSON (BLE) bzw. Ping-Struct (USB). Der Device-Information-Service ist unbrauchbar | `01` §8 |
| Verschlüsselung | keine | `05` §2 (H9) |
| Referenz-Code | `protocol/hwtest/` (nur lesende Befehle), Testdaten lokal in `work/device_data/` (gitignored) | `protocol/hwtest/README.md` |

**Fazit:** Für Auslesen, Dekodieren und Darstellen fehlt am Protokoll **nichts Grundsätzliches** mehr.
Was offen ist, sind Detailfragen (§2), Plattformtests (§3) und vor allem Produktentscheidungen (§4–§7).

## 2. Offene technische Punkte am Gerät

| # | Punkt | Bedeutung für das Programm | Wie klären |
|---|---|---|---|
| ~~L1~~ | **measureMode** geklärt (`04` §3a, `05` §9): 1/2/5/6 intern (Hände, Knie, Bauch, Brust), 3/4 Kabel (Handgelenke, Brust) | Ableitung und Elektroden im Arztbericht | erledigt 2026-12-09 |
| ~~L2~~ | **Gerätebefund** geklärt: 0 = Regular, 0xFFFFFFFF = Poor Signal (Messwerte dann 0) per Hardware. Einzelbits nur statisch, Test bewusst ausgelassen | Text „Gerätebefund“ im Bericht | erledigt 2026-12-09 (`05` §10) |
| ~~L3~~ | **Uhrzeit** geklärt (`05` §11): Die Geräteuhr lässt sich nicht auslesen, aber per BLE `SetTIME` (Ortszeit) sekundengenau stellen. `recordName` ist Geräte-Ortszeit ohne Zone | Das Programm bietet beim Auslesen „Uhr stellen“ an (immer bzw. nach Sommer-/Winterzeitwechsel), speichert die Aufnahmezeit als Ortszeit + Zeitzone des PCs. Ob das Gerät Sommerzeit selbst umstellt: vermutlich nein (ungeprüft). Per USB ist kein Uhrbefehl bekannt | erledigt 2026-12-09 |
| L4 | **Speicherkapazität** laut Bedienungsanleitung: **100 Aufzeichnungen „ohne Audio-Memo“**. Eine Audio-Memo-Funktion gibt es am Zielgerät nicht (Nutzerangabe; DlcRecord-Byte 16 „voice“ bei allen 10 Aufnahmen 0). Offen: Verhalten bei vollem Speicher (älteste überschreiben oder Aufnahme sperren) | Das Programm muss das **Archiv** sein, Abgleich über (SN, recordName). Bei ≥ 90 Einträgen in `1dlc.dat` warnen, Aufnahmen nie vom Gerät löschen (kein Löschbefehl getestet) | nur beobachtbar, wenn der Speicher voll ist |
| ~~L5~~ | **USB-Sitzung** geklärt (`05` §12): Ein Ping pro Aktivierung, dann beliebig viele Dateien. Pausen sind mit Heartbeat 0x06 (1 s) möglich, Ende mit 0x04. Ein zweiter Ping beendet die Sitzung | UX: Nutzer aktiviert den USB-Modus, das Programm wartet auf einen beantworteten Ping und holt dann alles in einem Durchgang. Nach dem Ende ist eine erneute Aktivierung am Gerät nötig | erledigt 2026-12-09 |
| L6 | **RT-Frames während des Downloads** (H11) | Der Parser muss Fremd-Frames überspringen (so gebaut) | Rohmitschnitt der Notifications |
| L7 | **Andere Aufnahmelängen**: Bietet das Gerät neben 30 s auch längere Messungen? | Format ist variabel (Größen im Header), UI und Bericht müssen mitwachsen | Gerätemenü bzw. Handbuch |
| L8 | Bytes 9–14 im Listeneintrag und 24–43 im Header (H24/H22) | ignorieren | – |

## 3. Plattform-Lücken (Windows/macOS)

| # | Punkt | Stand |
|---|---|---|
| P1 | **Windows** noch nicht getestet (hidapi und BLE über WinRT/bleak) | Die Hersteller-Software nutzt dieselbe hidapi; geringes Risiko. Eine Testrunde ist nötig |
| P2 | **macOS-Bluetooth-Freigabe**: Eine gebündelte App braucht `NSBluetoothAlwaysUsageDescription` in der Info.plist. Ohne die Freigabe meldet bleak „Bluetooth device is turned off“ (beim Test beobachtet) | Im Installer und Bundle berücksichtigen |
| P3 | **Signieren/Notarisieren** (macOS) bzw. Code-Signing (Windows), sonst Warnungen beim Start | Entwickler-Zertifikate nötig, falls weitergegeben wird |
| P4 | macOS-Sandbox (nur bei App-Store-Vertrieb): Entitlements `com.apple.security.device.bluetooth` / `.usb` | Für Direktvertrieb ohne Sandbox nicht nötig |
| P5 | MTU: macOS 131, Windows unbekannt | Das Protokoll ist MTU-unabhängig (Frames werden zusammengesetzt) |

## 4. Produktentscheidungen

> **Am 2026-12-09 vollständig entschieden**, siehe `07_anforderungen_reader_app.md` (inkl. Signalfilter, Lizenz GPL-3.0-or-later, Arbeitstitel „EKG-Archiv“, Deutsch/Englisch).
> Die Liste unten ist der ursprüngliche Fragenkatalog.

Ohne Hardware, nur Entscheidungen des Auftraggebers:

1. **Technik-Stack** (Empfehlung siehe §5).
2. **Personenzuordnung**: Das Gerät kennt nur A/B (bzw. „Einzelbetrieb“). Das Programm muss A/B einer Person zuordnen,
   und zwar mit Gültigkeitszeitraum, falls die Belegung wechselt. Die Personendaten (Name, Geburtsdatum, …) pflegt nur das Programm.
3. **Inhalt und Layout des Arztberichts** (Vorschlag §6).
4. **Exportformate** (Vorschlag §6).
5. **Datenschutz**: lokale Speicherung, Verschlüsselung der Datenbank ja/nein, Backup, Löschkonzept. Es sind Gesundheitsdaten (DSGVO Art. 9).
6. **Weitergabe**: nur Eigengebrauch oder Weitergabe an andere? Das bestimmt Signierung (P3) und Regulatorik (§7).
7. **Filter für die Anzeige**: Die Rohdaten sind ungefiltert. Die Hersteller-Filter (H13) sind nicht dekodiert.
   Vorschlag: eigene, offen dokumentierte Filter (Hochpass 0,5 Hz, Tiefpass 40 Hz, Netzfilter 50 Hz) zum Umschalten. Original immer unverändert speichern.

## 5. Architekturvorschlag (offen für spätere Befundung)

```mermaid
flowchart LR
    subgraph Transport
        U[USB-HID: hidapi] --> P
        B[BLE: bleak / CoreBluetooth / WinRT] --> P
    end
    P[Protokoll-Schicht<br/>AC-Frames / AA-55-Frames, CRC] --> D[Geräte-Session<br/>INFO/Ping, 1dlc.dat, Dateien]
    D --> R[Parser<br/>DlcRecord, EcgFile 44 B]
    R --> S[(Archiv<br/>SQLite + Originaldateien unverändert)]
    S --> V[Visualisierung]
    S --> E[Export<br/>Original, CSV, JSON, EDF+/WFDB, PDF]
    S --> A[Analyse-Plugins<br/>Schnittstelle, versioniert]
    A --> S
```

- **Empfehlung Stack: Python-Kern + Qt-Oberfläche (PySide6).** Begründung: Die erprobten Bibliotheken (hidapi, bleak) und das
  gesamte Analyse-Ökosystem (NeuroKit2, wfdb, scikit-learn, siehe Projektnotiz) sind Python. Die spätere Befundung braucht
  so keine Sprachgrenze. Plotten mit pyqtgraph (interaktiv) und matplotlib/reportlab (PDF). Verpackung mit PyInstaller oder Briefcase
  für Windows und macOS. Alternative: Rust/Tauri-Oberfläche mit Python als Analyse-Dienst. Das ist aufwendiger und lohnt sich nur bei hohen UI-Ansprüchen.
- **Schichten getrennt und ohne GUI testbar:** Transport ↔ Protokoll ↔ Parser ↔ Archiv. Tests mit CRC-Vektoren, aufgezeichneten
  Antwort-Frames und den Testdateien aus `work/device_data/` (kein Gerät nötig).
- **Archiv:** Originalbytes unveränderlich ablegen (Dateiname + SHA-256), Metadaten in SQLite: Gerät (SN, FW), Benutzerplatz,
  Person, Zeit, Header-Werte, Gerätebefund. Eindeutiger Schlüssel (SN, recordName). Schema mit Versionsnummer.
- **Analyse-Schnittstelle:** Eingabe = Signal in mV + 250 Hz + Metadaten. Ausgabe = Annotationen (Schläge, Rhythmusabschnitte,
  Labels, Konfidenz) mit Algorithmusname, -version und Zeitstempel. Ergebnisse werden **zusätzlich** gespeichert und überschreiben nie die Rohdaten.
  Mehrere Algorithmen nebeneinander möglich, im Bericht kennzeichnen.

## 6. Vorschläge Visualisierung, Export, Arztbericht

- **Visualisierung:** EKG-Streifen auf EKG-Papierraster (25 mm/s, 10 mm/mV), Zoom/Lupe, Filter umschaltbar. Zeitverläufe je Person:
  HR, QRS, QT/QTc, ST. Kalender- und Listenansicht. Pro Aufnahme RR-Tachogramm, Poincaré-Diagramm, HR-Serie. Vergleich zweier Aufnahmen.
- **Exporte:**
  - Original-`.dat`-Bytes (verlustfrei)
  - CSV (Zeit s, mV)
  - JSON (Header, Gerätebefund, Person, Gerät)
  - **EDF+** und/oder **WFDB** (Standard für Analyse-Werkzeuge)
  - später optional HL7 aECG oder DICOM-ECG
- **PDF-Arztbericht (Vorschlag):**
  - Kopf: Person, Geburtsdatum, Aufnahmezeit, Gerät, SN, Firmware, Ableitung und Elektrodenanlage (`measureMode`, `04` §3a)
  - Messwerte: HR, QRS, QT, QTc, ST, PVCs
  - Gerätebefund als Text (Bitmaske `04` §3a)
  - 30-s-Streifen in 3 × 10 s auf Raster, Filterangabe
  - optional Ergebnisse der automatischen Analyse mit Algorithmusversion
  - Hinweis „keine ärztliche Diagnose“

## 7. Regulatorik und Testdaten

- Software, die EKGs **automatisch befundet** (z. B. Vorhofflimmern), gilt bei Weitergabe als Medizinprodukt (EU-MDR, meist Klasse IIa).
  Für den Eigengebrauch ist das unkritisch. Im Programm sind die Ergebnisse als „Hinweis, keine Diagnose“ zu kennzeichnen.
- **Testdaten:** Bisher 4 Aufnahmen, alle mit Gerätebefund „Regular“. Für die Entwicklung fehlen Aufnahmen mit Artefakten, Befunden ≠ 0
  und verschiedenen Messarten (L1, L2). Für die Befundung kommen öffentliche Datensätze dazu (PhysioNet/CinC 2017, MIT-BIH).
  Gerätedaten kommen nie ins Repo (`work/` ist gitignored).

## 8. Nächste Schritte (Vorschlag, Reihenfolge)

1. Entscheidungen §4 (Stack, Personenzuordnung, Bericht, Datenschutz, Weitergabe).
2. Kurze Hardware-Runde für L1/L2/L3 (nur lesend; SetTIME nur mit Freigabe).
3. Kernbibliothek: Protokoll + Parser + Archiv mit Tests ohne Gerät.
4. Windows-Testrunde (P1).
5. Oberfläche, Visualisierung, Exporte, PDF.
6. Analyse-Schnittstelle mit einem ersten, klar gekennzeichneten Plugin (z. B. RR-Irregularität für Vorhofflimmern-Hinweis).
