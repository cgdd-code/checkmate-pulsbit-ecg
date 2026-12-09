# Anleitung

[English](GUIDE.md)

> **Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose.**

## 1. Voraussetzungen

- Ein **Checkme Plus** (siehe [README](../README.de.md)), mit dem mitgelieferten USB-Kabel oder Bluetooth.
- macOS 12 oder neuer oder Windows 10/11 (64 Bit). Linux geht für die Entwicklung; der Gerätezugriff ist dort ungetestet.
- [uv](https://docs.astral.sh/uv/) – installiert die passende Python-Version und alle Bibliotheken. Die Einrichtungsskripte
  installieren uv, falls es fehlt.
- Git, um das Repository zu klonen.

## 2. Installation

### macOS

```bash
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
./scripts/setup.sh          # installiert bei Bedarf uv, Python 3.12, Abhängigkeiten; führt die Tests aus
```

Für USB bringt das Python-Paket `hidapi` seine eigene Bibliothek mit; `hidapi` aus Homebrew ist nicht nötig.

### Windows

```powershell
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Ein Treiber ist nicht nötig: Das Gerät ist ein Standard-HID-Gerät. Bluetooth läuft über den Windows-Bluetooth-Stack (WinRT).

### Manuelle Einrichtung (jedes System)

```bash
uv sync --extra gui         # .venv mit allen Abhängigkeiten anlegen
uv run pytest               # optional: Tests ausführen
```

## 3. Starten

```bash
uv run checkmate-pulsbit-ecg-gui
```

Beim ersten Start muss der Hinweis „experimentelle Software, kein Medizinprodukt“ bestätigt werden.
Die Sprache folgt dem System; umstellen unter **Einstellungen → Sprache** (wirkt nach einem Neustart).

**Archivordner:** macOS `~/Library/Application Support/checkmate-pulsbit-ecg`, Windows
`%LOCALAPPDATA%\checkmate-pulsbit-ecg`. Ein Archiv der Vorgängerversion („ekg-archiv“) wird beim ersten Start automatisch
übernommen (kopiert); der alte Ordner bleibt unverändert.

## 4. Gerät auslesen

### Bluetooth

1. Am Gerät Bluetooth einschalten.
2. **Über Bluetooth auslesen** klicken. Das Programm fragt, ob zusätzlich die Geräteuhr auf die Rechnerzeit gestellt werden
   soll; das ist der einzige Befehl, der auf das Gerät schreibt.
3. Das Programm sucht `Pulsebit …`, verbindet sich (ohne Pairing) und lädt nur neue Aufnahmen.

macOS fragt einmal nach der Bluetooth-Freigabe für das Terminal (bzw. das Programm). Ohne Freigabe lautet die Meldung
„Bluetooth device is turned off“.

### USB

1. Kabel anschließen. Zuerst **Über USB auslesen** klicken, dann am Gerät den **USB-Modus** einschalten.
2. Das Programm wartet, bis das Gerät antwortet, und liest alles in einem Durchgang.
3. Nach jeder Sitzung verlässt das Gerät den USB-Modus. Für ein weiteres Auslesen den USB-Modus erneut einschalten.

## 5. Personen und Zuordnung

- Die Gerätebenutzer A und B werden automatisch als „Benutzer A“ / „Benutzer B“ angelegt. Umbenennen unter **Personen**.
- Aufnahmen aus dem Ein-Benutzer-Betrieb sind zunächst „nicht zugeordnet“. Markieren (Umschalt/Strg für mehrere),
  Rechtsklick → **… zuordnen zu**. Eine Begründung ist möglich.
- Falsch zugeordnete Aufnahmen werden genauso umgehängt. **Zuordnungshistorie** zeigt jede Änderung; die ursprüngliche
  Zuordnung des Geräts bleibt immer erhalten.

## 6. Ansehen

- Liste nach Person, Zeitraum oder per Klick auf Kalendertage filtern (Tage mit Aufnahmen sind markiert).
- Das EKG erscheint auf Millimeterpapier, 10 s pro Zeile. **An Fensterbreite anpassen** (Standard) nutzt die volle Breite;
  ausgeschaltet gilt der Zoom-Regler (100 % ≈ Echtgröße).
- Filter: Profil wählen (Roh, Monitor, Diagnostisch) oder einzelne Filter schalten. Die Originaldaten bleiben unverändert.

## 7. Export

**Exportieren …** schreibt einen Ordner mit den gewählten Formaten: Originaldateien (wieder einlesbar), CSV, JSON, EDF+, WFDB.
Wählbar sind die markierten Aufnahmen, alle der Liste oder das ganze Archiv. Der Anzeigefilter kann angewendet werden (nicht auf Originale).
Jeder Export enthält `LIESMICH.txt` und `export_manifest.json` mit Programmversion und Hinweisen.

## 8. PDF-Bericht

**Bericht (PDF) …** erstellt einen Bericht für die Ärztin oder den Arzt:

- **Ausführlich:** Kopf mit Zeiten, Person, Gerät, Ableitung, Messwerten und Gerätebefund, dann die vollständige Kurve
  (30 s = 1 Seite, 5 min = 5 Seiten).
- **Kompakt:** eine Zeile und die ersten 10 s je Aufnahme.
- **Verlauf:** Tabelle der Messwerte des Geräts; lässt sich auch an die anderen Varianten anhängen.

Mit **100 % / tatsächlicher Größe** drucken – dann gilt 25 mm = 1 s und die Eichzacke ist 10 mm = 1 mV.

## 9. Einstellungen und Backups

Bei jedem Start wird die Datenbank gesichert (Ordner `backups`). Die Anzahl der aufbewahrten Backups steht unter
**Einstellungen** (Standard 10, 0 = aus).

## 10. Kommandozeile

```bash
uv run checkmate-pulsbit-ecg --help
uv run checkmate-pulsbit-ecg read --usb
uv run checkmate-pulsbit-ecg list
uv run checkmate-pulsbit-ecg export --all --out ~/Desktop/ekg-export
uv run checkmate-pulsbit-ecg report --all --variant trend --out ~/Desktop/verlauf.pdf
```

## 11. Fehlerbehebung

| Problem | Lösung |
|---|---|
| USB: Programm wartet ständig | USB-Modus am Gerät eingeschaltet? Kabel direkt angeschlossen (kein Hub)? Nach einer beendeten Sitzung den USB-Modus erneut einschalten. |
| USB unter Windows: Gerät nicht gefunden | Geräte-Manager → „Eingabegeräte (Human Interface Devices)“ prüfen; ein anderes Programm (Hersteller-Software) kann das Gerät belegen – schließen. |
| Bluetooth: „turned off“ unter macOS | Systemeinstellungen → Datenschutz & Sicherheit → Bluetooth: Terminal bzw. das Programm erlauben. |
| Bluetooth: Gerät nicht gefunden | Bluetooth-Modus am Gerät aktiv? Hersteller-App auf dem Handy getrennt? |
| Ungewöhnliche Dauer / „5-Minuten-Aufnahme ohne Kabel“ | Nur ein Hinweis; die Aufnahme wird trotzdem importiert. |

## 12. Entwicklung

Siehe [AGENTS.md](../AGENTS.md), [TRANSLATING.md](../TRANSLATING.md) und [protocol/](../protocol/README.de.md).
