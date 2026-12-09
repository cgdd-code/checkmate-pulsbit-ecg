# EKG-Archiv (Arbeitstitel)

> **Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose.**
> *Experimental software – not a medical device – not a medical diagnosis.*

Liest Einkanal-EKGs eines **Checkme Plus** (USB-Gerätetyp 53, Bluetooth-Name „Pulsebit ####“) über USB oder Bluetooth LE aus
und verwaltet sie lokal: Personen A/B frei benennbar, nachträgliche Zuordnung mit Historie, Backups beim Start.
Geplant: Oberfläche (Qt), Kalender, Darstellung auf EKG-Papier, Arztberichte (PDF), Exporte (CSV, JSON, EDF+, WFDB),
umschaltbare Signalfilter und eine offene Schnittstelle für automatische Analysen.

Projekt-URL: https://github.com/PLATZHALTER/ekg-archiv (Platzhalter)

## Stand

| Baustein | Stand |
|---|---|
| Protokoll USB/BLE, CRC-8 | fertig, getestet |
| Dateiformate (`1dlc.dat`, `usr.dat`, Wellenform) | fertig, mit echten Aufnahmen geprüft |
| Auslesen USB/BLE | fertig, am Gerät erprobt: USB und BLE, Voll- und Folgeauslesen, Ergebnisse byte-identisch |
| Archiv (SQLite + Originaldateien, Personen, Zuordnung, Historie, Backups) | fertig, getestet |
| Signalfilter (Hochpass, Median-Grundlinie, Tiefpass, Netzfilter, Glättung; Profile) | fertig, getestet |
| Exporte (Original, CSV, JSON, EDF+, WFDB) | fertig, EDF+/WFDB mit pyedflib/wfdb gegengeprüft |
| Kommandozeile | vorläufig |
| Oberfläche (PySide6): Auslesen, Liste, Kalender, Personen/Zuordnung, EKG-Papier mit Filtern, Export | erste Fassung |
| Übersetzungen Deutsch/Englisch (Qt `.ts`, erweiterbar, siehe [TRANSLATING.md](TRANSLATING.md)) | fertig |
| Aufnahmedauer 30 s / 60 s / 5 min | unterstützt (60 s / 5 min noch ohne echte Aufnahme) |
| PDF-Arztberichte (ausführlich, kompakt, Verlauf; A4 quer, 25 mm/s, 10 mm/mV) | fertig |
| Analyse-Schnittstelle für automatische Auswertung | offen |

## Installation (Entwicklung)

```bash
brew install uv hidapi        # macOS
uv sync
uv run pytest
```

## Oberfläche starten

```bash
uv sync --extra gui
uv run ekg-archiv-gui
```

Beim ersten Start muss der Hinweis „experimentell, kein Medizinprodukt“ bestätigt werden.

## Kommandozeile

```bash
uv run ekg-archiv read --usb          # am Gerät den USB-Modus einschalten
uv run ekg-archiv read --ble          # am Gerät Bluetooth einschalten
uv run ekg-archiv list
uv run ekg-archiv persons
uv run ekg-archiv rename-person 1 "Name"
uv run ekg-archiv assign --to 1 --unassigned       # Einzelbetrieb-Aufnahmen zuordnen
uv run ekg-archiv history <record_uuid>
uv run ekg-archiv set-backups 20
uv run ekg-archiv export --all --out ~/Desktop/ekg-export                 # alles, alle Formate, roh
uv run ekg-archiv export --person 1 --from 2026-12-01 --to 2026-12-31 \
    --format csv edf --filter monitor --out ~/Desktop/ekg-dezember
uv run ekg-archiv export --day 2026-12-09 --out ~/Desktop/ekg-tag
uv run ekg-archiv report --person 1 --from 2026-12-01 --to 2026-12-31 --variant detailed --trend \
    --out ~/Desktop/ekg-bericht.pdf                                       # PDF-Arztbericht
```

Filterprofile: `raw` (Standard), `monitor` (0,5–40 Hz + 50 Hz), `diagnostic` (0,05–100 Hz + 50 Hz).
Gefiltert werden nur CSV/EDF+/WFDB; die Originaldateien und die Rohsamples im JSON bleiben unverändert.
Jeder Export enthält `LIESMICH.txt` und `export_manifest.json` mit Programmversion, Filter und Hinweistext.

Archivordner: macOS `~/Library/Application Support/ekg-archiv`, Windows `%LOCALAPPDATA%\ekg-archiv`
(oder `--data-dir` bzw. `EKG_ARCHIV_DATA`).

### USB-Hinweis

Das Gerät beendet den USB-Modus nach jeder Sitzung. Das Programm wartet, bis das Gerät antwortet, holt alles in einem
Durchgang und beendet die Sitzung. Für das nächste Auslesen den USB-Modus am Gerät erneut einschalten.

## Testdaten

Die Tests nutzen künstliche Daten. Echte Aufnahmen sind Gesundheitsdaten und gehören **nie** ins Repository.
Optionaler Test mit lokalen Gerätedateien: `EKG_ARCHIV_TESTDATA=<Ordner mit 1dlc.dat> uv run pytest`.

## Grundlage

Protokoll- und Formatbeschreibung: separates Analyseprojekt (docs/00–07), dort auch die Anforderungen (`R-…`).
Es werden keine Hersteller-Binaries weitergegeben. Schreibend ist nur „Uhr stellen“ (`read --ble --set-time`).

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE).
