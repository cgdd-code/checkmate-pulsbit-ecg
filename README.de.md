# Checkmate Pulsbit ECG

[Website](https://cgdd-code.github.io/checkmate-pulsbit-ecg/de/) · [English](README.md) · [Anleitung](docs/ANLEITUNG.md) · [Protokoll & Dateiformate](protocol/README.de.md) · [Änderungen](CHANGELOG.md)

> **Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose.**
> Gerätebefunde und etwaige Auswertungen des Programms sind nur Hinweise. Bei Beschwerden wenden Sie sich an eine Ärztin oder einen Arzt.

Desktop-Programm für **macOS und Windows**, das Einkanal-EKGs eines **Checkme Plus** über **USB oder Bluetooth LE**
ausliest, in einem lokalen Archiv verwaltet, auf EKG-Papier anzeigt, automatisch auswertet (als Hinweis), in offenen
Formaten exportiert und als Arztbericht druckt.

![Hauptfenster mit Kalender, Aufnahmeliste, automatischer Analyse und EKG auf Millimeterpapier](docs/images/de/main.png)

<img src="docs/images/device.svg" align="right" width="200" alt="Zeichnung des Checkme Plus">

**Unterstütztes Gerät:** nur das **Checkme Plus** (USB-Gerätetyp 53, in der Windows-App des Herstellers „Pulsebit EX“;
Bluetooth-Name `Pulsebit NNNN`; getestet mit Firmware V2.2). Andere Checkme- oder Pulsebit-Modelle werden nicht unterstützt.

> **Keine Verbindung zu den Markeninhabern.** „Checkme“, „Pulsebit“ und „ViHealth“ sind Marken ihrer jeweiligen Inhaber.
> Dieses Projekt ist unabhängig und steht in keinerlei Verbindung zu den Markeninhabern oder Herstellern; es wird von
> ihnen weder unterstützt noch geprüft.

## Warum dieses Programm?

Der Hersteller liefert durchaus Software zum Gerät – aber verteilt auf zwei Programme, die jeweils etwas nicht können
(Stand der untersuchten Versionen: ViHealth 2.75 fürs Handy, Checkme Browser Pro 2.5.0 für den PC):

| | Handy-App (ViHealth) | PC-Programm des Herstellers (Checkme Browser Pro) | **Checkmate Pulsbit ECG** |
|---|---|---|---|
| Verbindung | Bluetooth | **nur USB** | **USB und Bluetooth** |
| Automatische (KI-)Analyse | ja | **nein** | ja, zwei offene, regelbasierte Engines – als Hinweis |
| Rechner | – | Windows | **macOS und Windows** |

Wer seine Aufnahmen am Computer aufbewahren und ansehen wollte, musste also das USB-Kabel nehmen und auf eine
automatische Auswertung verzichten; das untersuchte PC-Programm läuft zudem nur unter Windows. Dieses Projekt schließt
die Lücke: ein Desktop-Programm, das das Gerät so ausliest, wie es gerade passt, alles in einem lokalen Archiv behält
und eine offene, dokumentierte Analyse, offene Exportformate und Berichte im Originalmaßstab ergänzt. Das
Geräteprotokoll wurde eigenständig ermittelt und ist in [protocol/](protocol/README.de.md) für alle dokumentiert, die
eigene Software schreiben möchten.

## Funktionen

**Gerät auslesen**
- USB (HID, ohne Treiber) oder Bluetooth LE (ohne Pairing); nur neue Aufnahmen werden geholt, Dubletten und Konflikte
  werden erkannt.
- Nur lesend: Der einzige Schreibbefehl ist das Stellen der Geräteuhr, und nur nach Ihrer Bestätigung.
- Aufnahmedauer 30 s, 60 s und 5 min (5 min mit Kabelelektroden).

**Archiv und Personen**
- Lokales SQLite-Archiv; die Original-Gerätedateien werden unverändert gespeichert (SHA-256), automatische Backups bei
  jedem Start.
- Ein- und Zwei-Benutzer-Betrieb (A/B): Benutzer benennen, Aufnahmen nachträglich zuordnen (einzeln oder gesammelt),
  falsch zugeordnete umhängen; jede Änderung wird mit Zeit und Begründung protokolliert.

**Ansehen**
- Liste mit Messwerten, Befund des Geräts und Ihrer Notiz; Filter nach Person, Zeitraum, Kalendertagen (gewählte Tage
  mit Haken), Auffälligkeit (Gerätebefund, Analyse-Hinweis, Symptom) und Herzfrequenz-Bereich.
- EKG auf Millimeterpapier mit Eichzacke: 25/50 mm/s, 5/10/20 mm/mV, umdrehbar; an die Fensterbreite angepasst oder in
  Echtgröße.
- **Messzirkel** zum Nachmessen von Abständen (ms, /min) und Spannungen (mV) direkt auf dem Papier; Übersichtszeile der
  ganzen Aufnahme.
- **Mittelwertschlag** (alle Schläge übereinander, Extrasystolen markiert) und **Rhythmus-Grafiken** (Tachogramm,
  Poincaré-Diagramm, RR-Histogramm).
- **Große EKG-Ansicht**, die alles andere ausblendet, und ◀/▶ zum Blättern durch die Aufnahmen.
- **Vergleich** zweier Aufnahmen: Kurven untereinander und Mittelwertschläge übereinander.
- Umschaltbare nullphasige Filter: Profile Roh/Monitor/Diagnostisch oder eigene Kombination (Hochpass,
  Median-Grundlinie, Tiefpass, 50/60-Hz-Netzfilter, Glättung). Die Originaldaten ändern sich nie.

**Automatische Analyse – Hinweis, nie Diagnose**
- Offene Plugin-Schnittstelle mit zwei Engines: **Checkmate Basic** (eigene; R-Zacken, Signalqualität,
  Herzfrequenzvariabilität, Hinweise auf unregelmäßigen Rhythmus vereinbar mit Vorhofflimmern, langsamen/schnellen Puls,
  Extrasystolen) und **[NeuroKit2](https://github.com/neuropsychology/NeuroKit)** (zusätzlich P/QRS/T-Abgrenzung: QRS,
  QT, QTc, PR).
- Zuerst wird die Signalqualität geprüft; aus schlechten Signalen gibt es keine Rhythmus-Hinweise.
- Ergebnisse mit Engine-Name und -Version gespeichert; R-Zacken auf dem Papier, in Berichten und Exporten markiert.
- Validiert gegen die öffentlichen PhysioNet-Datenbanken: [docs/validation.md](docs/validation.md).

**Notizen und Verlauf**
- **Notizen und Symptome** je Aufnahme (Herzstolpern, Schwindel, nach Belastung, …) – in Liste, Berichten und Exporten.
- **Verlauf** je Person: Herzfrequenz, QTc, QRS, ST und RMSSD über Wochen und Monate; Auffälliges rot markiert.

**Berichte und Export**
- PDF-Arztberichte: ausführlich (wahlweise mit Seite für Mittelwertschlag und Rhythmus), kompakt, Verlauf mit
  Diagrammen – A4 quer, im Originalmaßstab, mit Analyse und Notizen.
- Exporte: Original-Gerätedateien, CSV, JSON, EDF+, WFDB – eine Aufnahme, eine Auswahl, die Liste oder alles.

**Außerdem**
- Oberfläche auf Deutsch und Englisch; weitere Sprachen ohne Code-Änderung ([TRANSLATING.md](TRANSLATING.md)).
- Eingebaute Hilfe (F1) – die [Anleitung](docs/ANLEITUNG.md) mit Bildern.
- Kommandozeile für Skripte (`read`, `list`, `export`, `report`, `analyze`).

| Große EKG-Ansicht mit Messzirkel | Mittelwertschlag | Rhythmus-Grafiken |
|---|---|---|
| ![Große EKG-Ansicht mit Messzirkel](docs/images/de/large.png) | ![Mittelwertschlag](docs/images/de/median.png) | ![Rhythmus-Grafiken](docs/images/de/rhythm.png) |

| Verlauf | Vergleich | PDF-Bericht |
|---|---|---|
| ![Verlauf](docs/images/de/trend.png) | ![Vergleich](docs/images/de/compare.png) | ![PDF-Bericht](docs/images/de/report.png) |

Die Bilder zeigen künstliche Daten und erfundene Personen.

## Herunterladen und installieren

- **Windows:** Zu jedem Release gibt es `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` unter
  [Releases](https://github.com/cgdd-code/checkmate-pulsbit-ecg/releases) – entpacken, `Checkmate Pulsbit ECG.exe`
  starten. Nicht signiert, daher fragt SmartScreen einmal: „Weitere Informationen“ → „Trotzdem ausführen“.
- **macOS (Apple Silicon):** `checkmate-pulsbit-ecg-X.Y.Z-macos-arm64.dmg` aus denselben Releases – öffnen und die
  App in „Programme“ ziehen. Sie ist nur ad-hoc signiert, nicht notarisiert: beim ersten Start Systemeinstellungen →
  Datenschutz & Sicherheit → „Dennoch öffnen“ (ältere macOS: Rechtsklick → Öffnen). Oder selbst bauen (für die
  Architektur des bauenden Macs):

  ```bash
  ./scripts/build_macos.sh
  ```

- **Aus dem Quellcode** (macOS, Windows, Linux für die Entwicklung):

  ```bash
  ./scripts/setup.sh                 # Windows: powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
  uv run checkmate-pulsbit-ecg-gui
  ```

## Hilfe

- Im Programm: Werkzeugleiste **Hilfe** oder **F1**.
- [Anleitung](docs/ANLEITUNG.md): Installation, Gerät auslesen, Personen, Ansehen, Analyse, Berichte, Export,
  Tastenkürzel, Fehlerbehebung.

## Wie dieses Programm entstanden ist (Vibe Coding)

Diese Anwendung ist durch **„Vibe Coding“** entstanden: Programmcode, Dokumentation, die Gerätedokumentation in
`protocol/`, Zeichnungen und Icon wurden weitgehend von einem KI-Programmierassistenten (**Claude Code** von Anthropic)
geschrieben – Schritt für Schritt angeleitet von einem Menschen, der die Ziele gesetzt, die Funktionen ausgewählt, das
Programm am echten Gerät getestet und die Ergebnisse geprüft hat. Nichts davon wurde Zeile für Zeile von einer
erfahrenen Entwicklerin oder einem erfahrenen Entwickler für Medizinsoftware geschrieben.

Der Code ist durch automatische Tests abgesichert und die Analyse wurde an öffentlichen Referenzdaten geprüft; trotzdem
können Fehler enthalten sein, die ein klassischer Entwicklungs- und Prüfprozess gefunden hätte. Auch deshalb ist das
Programm **kein Medizinprodukt** und seine Ergebnisse sind nur Hinweise.

## Stand

| Teil | Stand |
|---|---|
| USB- und Bluetooth-Protokoll, Dateiformate | fertig, am Gerät getestet (macOS) |
| Archiv, Personen, Zuordnungshistorie, Backups | fertig |
| Filter, Exporte, PDF-Berichte | fertig |
| Automatische Analyse (eigene Engine, NeuroKit2) | fertig, an PhysioNet validiert |
| Oberfläche (PySide6/Qt), eingebaute Hilfe | fertig |
| Windows-Programm | wird zu jedem Release gebaut; **mit dem Gerät noch nicht getestet** |
| Aufnahmen mit 60 s / 5 min | unterstützt, noch nicht mit echter Aufnahme geprüft |

## Aufbau des Repositorys

| Pfad | Inhalt |
|---|---|
| `src/checkmate_pulsbit_ecg/` | Programm (protocol, device, archive, dsp, analysis, export, gui) |
| `tests/` | Tests (nur künstliche Daten) |
| `protocol/` | **eigenständige** Dokumentation von Gerät, Protokollen und Dateiformaten – für alle, die eigene Software schreiben |
| `docs/` | Anleitung (DE/EN) mit Bildern, Validierung, Anforderungen |
| `packaging/`, `scripts/` | App-Bau (PyInstaller), Einrichtungs- und Bauskripte |
| `tools/` | Entwicklerwerkzeuge (Übersetzungen, Engine-Validierung, Screenshots) |

## Datenschutz

Aufnahmen sind Gesundheitsdaten. Das Programm speichert sie nur lokal und sendet nichts irgendwohin. Echte Gerätedaten
nie in ein Repository einchecken; Tests und Screenshots verwenden künstliche Daten.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE). Die Dokumentation in `protocol/` gehört zum Repository und steht unter
derselben Lizenz. Fremdkomponenten (NeuroKit2, Qt for Python, NumPy, SciPy, …) und ihre Lizenzen:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
