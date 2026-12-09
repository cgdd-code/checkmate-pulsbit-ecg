# 07 · Anforderungen an die Reader-App (Entscheidungen des Auftraggebers)

> Verweise wie `04` §3a oder `05` §12 beziehen sich auf die Dokumente in [`protocol/`](../protocol/README.de.md).
> Umgesetzt in Checkmate Pulsbit ECG ab v0.1.0, Stand siehe [CHANGELOG](../CHANGELOG.md).

**Stand: 2026-12-09.** Grundlage: Lückenanalyse `06`, Entscheidungen des Auftraggebers zu `06` §4.
Zielgerät: Checkme Plus (ASIN B0BBRGNNLH, Typ 53, `00` „Zielgerät“). Anforderungs-IDs `R-…` sind für spätere Verweise gedacht.
Vorschläge zur Umsetzung sind als **Vorschlag** markiert; sie sind noch nicht entschieden. Alle Fragen aus `06` §4 sind beantwortet.

## 1. Technik (Entscheidung 1)

- **R-TEC-1** Python-Kern + Qt-Oberfläche (PySide6), plattformübergreifend Windows und macOS (Empfehlung `06` §5 angenommen).
- **R-TEC-2** Schichten getrennt und ohne GUI testbar: Transport (hidapi, bleak) → Protokoll → Parser → Archiv → Visualisierung/Export/Analyse.
- **R-TEC-3** Analyse-Schnittstelle für spätere automatische Befundung (`06` §5): Ergebnisse versioniert und zusätzlich gespeichert, Rohdaten unverändert.
- **R-TEC-4** Windows-Test wird später nachgeholt (Entscheidung 8, `06` P1).

## 2. Personen und Zuordnung (Entscheidung 2)

- **R-PER-1** Die Gerätebenutzer „A“ und „B“ lassen sich im Archiv frei benennen. Ohne Benennung heißen sie „Benutzer A“ / „Benutzer B“.
- **R-PER-2** Aufnahmen aus dem Ein-Benutzer-Betrieb (Gerätebyte 15 = 0, `04` §2) lassen sich nachträglich einer Person zuordnen,
  **einzeln oder gesammelt** (Mehrfachauswahl, Zeitraum, „alle nicht zugeordneten“).
- **R-PER-3** Aufnahmen, die schon am Gerät falsch zugeordnet waren (A statt B usw.), lassen sich im Programm **umhängen**.
- **R-PER-4** Jede Aufnahme ist eindeutig identifiziert. Jede Zuordnungsänderung wird mit Zeitstempel protokolliert
  (vorher → nachher, Quelle „Gerät“ / „manuell“, optional Begründung). Die ursprüngliche Gerätezuordnung bleibt immer erhalten.

**Vorschlag Identifikation:**

| Kennung | Zweck |
|---|---|
| `record_uuid` (UUID v4, beim ersten Import vergeben) | interne, stabile ID; Fremdschlüssel überall |
| fachlicher Schlüssel (`device_sn`, `recordName`) | Dublettenerkennung beim erneuten Auslesen; eindeutig je Gerät |
| `sha256` der Original-Wellenformdatei (und des 17-B-Listeneintrags) | Integrität. Gleicher Schlüssel + anderer Hash → Konflikt melden, nichts überschreiben |

CRC-8/CRC-32 reichen als Identität nicht (Kollisionen). Sie dienen nur der Übertragungsprüfung.

**Vorschlag Datenmodell Zuordnung:**
- `recording.device_user_slot`: 0/1/2 vom Gerät, unveränderlich.
- `recording.person_id`: aktuelle Zuordnung.
- `assignment_history`: (`record_uuid`, `old_person_id`, `new_person_id`, `changed_at` UTC, `source`, `note`).
- `person`: (`person_id`, Anzeigename, optional weitere Angaben für den Bericht). Personen sind von Geräteslots unabhängig: Eine Person kann Aufnahmen aus mehreren Slots und Geräten haben.

## 3. Arztbericht (Entscheidung 3)

- **R-REP-1** Mehrere Berichtsvarianten. Eine oder mehrere Aufnahmen werden auf **EKG-Millimeterpapier** dargestellt
  (Vorschlag: 25 mm/s, 10 mm/mV, 1-mm- und 5-mm-Raster, Eichzacke 1 mV).
- **R-REP-2** Kopf mit Zeitstempeln (Aufnahmezeit, Erstellungszeit des Berichts), Person, erzeugendem Gerät (Modell, SN, Firmware, Messart/Ableitung `04` §3a),
  erzeugendem **Programm mit Versionsnummer** und **Link auf das GitHub-Projekt** (vorerst Platzhalter, z. B. `https://github.com/PLATZHALTER/PLATZHALTER`).
- **R-REP-3** Auf jeder Seite der Hinweis „Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose“ (siehe R-LEG).

**Vorschlag Varianten:**
- (a) **Einzelaufnahme**: Kopf, Messwerte (HR, QRS, QT, QTc, ST, PVCs), Gerätebefund-Text, Kurve in 10-s-Zeilen:
  30 s = 3 Zeilen (1 Seite), 60 s = 6 Zeilen (1 Seite), 5 min = 30 Zeilen (mehrere Seiten, siehe R-DEV-6).
- (b) **Mehrere Aufnahmen, ausführlich**: je Aufnahme ein Abschnitt wie (a).
- (c) **Mehrere Aufnahmen, kompakt**: je Aufnahme ein 10-s-Streifen + Kopfzeile, mehrere pro Seite.
- (d) optional **Verlauf**: Tabelle/Trend der Messwerte über die ausgewählten Aufnahmen.

## 4. Exporte (Entscheidung 4)

- **R-EXP-1** Formate: Original-`.dat`-Bytes, CSV (Zeit s, mV), JSON (Metadaten, Header, Gerätebefund, Zuordnung), EDF+, WFDB, PDF-Bericht (später optional HL7 aECG / DICOM-ECG).
- **R-EXP-2** Auswahl: **einzelne Aufnahme**, **ausgewählte Aufnahmen**, **Zeitraum**, **komplett**. Jeweils für eine Person oder alle.
- **R-EXP-3** Jeder Export enthält Programmname, Version und den Hinweis aus R-LEG (Kopf/Metadaten bzw. Begleitdatei).

## 5. Speicherung und Datenschutz (Entscheidung 5)

- **R-STO-1** Lokaler Speicherort (Benutzerprofil, z. B. Application Support bzw. %APPDATA%), wählbar.
- **R-STO-2** **Automatisches Datenbank-Backup bei jedem Programmstart**. Die Anzahl der aufbewahrten Backups ist in der Anwendung konfigurierbar (Rotation).
  **Vorschlag:** SQLite-Online-Backup-API, Dateiname mit Zeitstempel, Standard 10.
- **R-STO-3** **Verschlüsselung vorbereiten**, aber noch nicht umsetzen. **Vorschlag:** Speicherzugriff nur über eine Speicherschicht
  (DB + Originaldatei-Ablage), damit später SQLCipher bzw. Dateiverschlüsselung mit Schlüssel im OS-Schlüsselbund (Keychain / Windows Credential Manager)
  ohne Umbau der übrigen Schichten eingesetzt werden kann.
- **R-STO-4** Originaldateien unveränderlich ablegen (Name = `record_uuid` oder `sha256`). Gerätedaten nie ins Repository.

## 6. Veröffentlichung und Recht (Entscheidung 6)

- **R-LEG-1** Spätere Veröffentlichung (GitHub), zunächst **unsigniert** für macOS und Windows. Die Installationsanleitung erklärt die Warnungen
  (macOS Gatekeeper: „Öffnen“ über das Kontextmenü bzw. Quarantäne-Attribut; Windows SmartScreen: „Weitere Informationen → Trotzdem ausführen“).
- **R-LEG-2** Alle Funktionen sind deutlich als **experimentell** und **kein Medizinprodukt** gekennzeichnet: beim ersten Start (Bestätigung),
  im Über-Dialog, in jedem Bericht und Export. Automatische Analysen (später) heißen „Hinweis“, nie „Diagnose“.
- **R-LEG-3** Keine Weitergabe der Hersteller-Binaries. Das Programm spricht das Gerät nur mit den dokumentierten Befehlen an (`01`–`04`).
  Schreibend ist nur „Uhr stellen“ (`05` §11), und nur nach Bestätigung durch den Nutzer.
- Lizenz: GPL-3.0-or-later (R-LIC-1).

## 7. Auswahl, Filter, Kalender (Entscheidung 7)

- **R-SEL-1** Die Auswahl für die Anzeige funktioniert wie die Exportauswahl (R-EXP-2): einzeln, Mehrfachauswahl, Zeitraum, alle, je Person.
- **R-SEL-2** **Kalenderansicht**: Monatsblatt mit markierten Tagen, an denen Aufnahmen vorliegen. Einzelne Tage (auch mehrere) lassen sich anklicken und so auswählen.

### 7.1 Signalfilter (entschieden 2026-12-09)

- **R-FIL-1** Alle sinnvollen Signalfilter umsetzen, **einzeln umschaltbar**. Standard: **aus** (Rohsignal).
- **R-FIL-2** Gefiltert wird nur für Anzeige, Bericht und Export auf Wunsch. Die Originaldaten bleiben unverändert. Die aktive Filterkette steht im Bericht und in den Export-Metadaten.
- **R-FIL-3** Die Filter laufen **nullphasig** (vorwärts/rückwärts, z. B. `filtfilt`), damit ST-Strecke und QRS-Form nicht verschoben werden.

**Vorschlag Filterkatalog** (Abtastrate 250 Hz, Nyquist 125 Hz):

| Filter | Einstellungen | Zweck |
|---|---|---|
| Hochpass (Grundlinie) | 0,05 Hz (diagnostisch, ST-schonend) / 0,5 Hz (Monitor) | Grundlinienschwankung, Atmung |
| Grundlinie per Median | zweistufiger Median (200 ms / 600 ms) | Alternative zum Hochpass, gut für ST |
| Tiefpass | 40 Hz (Monitor) / 100 Hz (nahe diagnostisch) | Muskelzittern, Rauschen |
| Netzfilter (Notch) | 50 Hz / 60 Hz, schmalbandig | Netzbrummen |
| Glättung (optional) | gleitender Mittelwert, wenige Samples | nur für unruhige Kabelaufnahmen |

Voreinstellungen als Profile, z. B. „Roh“, „Monitor (0,5–40 Hz + 50 Hz)“, „Diagnostisch (0,05–100 Hz + 50 Hz)“.

## 8. Lizenz, Arbeitstitel, Sprache (entschieden 2026-12-09)

- **R-LIC-1** Lizenz **GPL-3.0-or-later**, damit später auch GPL-Analysebibliotheken eingebunden werden dürfen (z. B. OSEA, py-ecg-detectors, HeartPy; Projektnotiz).
  Die bisher geplanten Abhängigkeiten sind damit vereinbar: PySide6 (LGPL-3.0), bleak (MIT), hidapi (BSD-Variante), NeuroKit2 (MIT), wfdb (MIT),
  pyqtgraph (MIT), reportlab (BSD), pyEDFlib (BSD). Vor dem ersten Release die Lizenzen erneut prüfen.
- **R-NAM-1** Vorerst ein **Arbeitstitel**: „**EKG-Archiv**“; seit v0.5.0 heißt das Projekt **„Checkmate Pulsbit ECG“** (`checkmate-pulsbit-ecg`).
  Bewusst ohne Herstellernamen („Checkme“, „Pulsebit“, „Viatom“), um Markenprobleme zu vermeiden. Der Name ist austauschbar und steht deshalb nur an einer Stelle (Konfiguration).
- **R-I18N-1** Oberfläche, Berichte und Export-Texte auf **Deutsch und Englisch**.
- **R-I18N-2** Vorbereitet für weitere Sprachen ohne Code-Änderung. **Vorschlag:** Qt-Übersetzungssystem (`tr()`, `.ts`-Dateien, mit Qt Linguist bearbeitbar).
  Quelltexte auf Englisch, Deutsch als erste Übersetzung. Datums-/Zahlenformate über `QLocale`. Berichte nutzen dieselben Übersetzungsdateien.
  Eine kurze Anleitung „So fügen Sie eine Sprache hinzu“ kommt ins Projekt.

## 9. Geräteanbindung (aus den Hardware-Tests)

- **R-DEV-1** USB nach der sicheren Regel (`05` §12): ein Ping pro Aktivierung, Dateien am Stück, Heartbeat 0x06 in Pausen, Ende 0x04.
  Nutzerführung: „USB-Modus am Gerät einschalten“, warten auf einen beantworteten Ping.
- **R-DEV-2** BLE: Gerät über den Namen „Pulsebit …“ finden, ohne Pairing, INFO → `1dlc.dat` → nur neue Aufnahmen laden (Dublettenprüfung R-PER-4).
- **R-DEV-3** „Geräteuhr stellen“ als Option beim Auslesen (BLE), mit Bestätigung.
- **R-DEV-4** Warnung, wenn das Gerät ≥ 90 Aufnahmen enthält (Kapazität 100, `06` L4). Nie Aufnahmen auf dem Gerät löschen.
- **R-DEV-5** Benutzerbyte 15, Messart (Byte 20), Gerätebefund (`result`) und „Poor Signal“ gemäß `04` §2/§3a übernehmen.
- **R-DEV-6** Aufnahmedauer **30 s, 60 s oder 5 min** (am Gerät einstellbar; 5 min nur mit Kabel-Elektroden). Keine feste Länge annehmen.
  Abweichungen (andere Dauer, 5 min ohne Kabel) werden als Hinweis gemeldet, nicht abgelehnt. Anzeige, Bericht und Export müssen alle Längen beherrschen
  (`04` §3a, H26).
