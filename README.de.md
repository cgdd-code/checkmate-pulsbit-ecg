# Checkmate Pulsbit ECG

[English](README.md) · [Anleitung](docs/ANLEITUNG.md) · [Protokoll & Dateiformate](protocol/README.de.md) · [Änderungen](CHANGELOG.md)

> **Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose.**
> Gerätebefunde und etwaige Auswertungen des Programms sind nur Hinweise. Bei Beschwerden wenden Sie sich an eine Ärztin oder einen Arzt.

Desktop-Programm (macOS, Windows), das Einkanal-EKGs eines **Checkme Plus** über **USB** oder **Bluetooth LE** ausliest,
in einem lokalen Archiv verwaltet und anzeigt, exportiert und als Bericht druckt.

**Unterstütztes Gerät:** nur das **Checkme Plus** (USB-Gerätetyp 53, in der Windows-App des Herstellers „Pulsebit EX“;
Bluetooth-Name `Pulsebit NNNN`; getestet mit Firmware V2.2). Andere Checkme- oder Pulsebit-Modelle werden nicht unterstützt.

> **Keine Verbindung zu den Markeninhabern.** „Checkme“, „Pulsebit“ und „ViHealth“ sind Marken ihrer jeweiligen Inhaber.
> Dieses Projekt ist unabhängig und steht in keinerlei Verbindung zu den Markeninhabern oder Herstellern; es wird von
> ihnen weder unterstützt noch geprüft.

## Funktionen

- Auslesen über USB oder Bluetooth; nur neue Aufnahmen werden geholt, Dubletten und Konflikte werden erkannt.
- Ein- und Zwei-Benutzer-Betrieb (A/B). Benutzer frei benennen, Aufnahmen nachträglich zuordnen (einzeln oder gesammelt),
  falsch zugeordnete Aufnahmen umhängen; jede Änderung wird mit Zeitstempel protokolliert.
- Liste, Kalender (einzelne Tage wählen), Zeitraum- und Personenfilter.
- EKG auf Millimeterpapier (25 mm/s, 10 mm/mV, Eichzacke); umschaltbare nullphasige Filter
  (Hochpass, Median-Grundlinie, Tiefpass, 50/60-Hz-Netzfilter, Glättung).
- Aufnahmedauer 30 s, 60 s und 5 min.
- Exporte: Original-Gerätedateien, CSV, JSON, EDF+, WFDB – für eine Aufnahme, eine Auswahl, einen Zeitraum oder alles.
- PDF-Arztberichte: ausführlich, kompakt, Verlaufstabelle – A4 quer, im Originalmaßstab.
- Lokales SQLite-Archiv mit unveränderlichen Originaldateien, automatische Backups bei jedem Start (Anzahl einstellbar).
- Oberfläche auf Deutsch und Englisch; weitere Sprachen ohne Code-Änderung ([TRANSLATING.md](TRANSLATING.md)).
- Automatische Analyse als **Hinweis, nie als Diagnose**, über eine offene Plugin-Schnittstelle: eigene Engine
  (R-Zacken, Signalqualität, Herzfrequenzvariabilität, Hinweise auf unregelmäßigen Rhythmus/Vorhofflimmern, langsamen/
  schnellen Puls, Extrasystolen) und NeuroKit2 (zusätzlich P/QRS/T-Abgrenzung); Ergebnisse mit Engine-Name und -Version
  gespeichert, R-Zacken auf dem Papier, in Berichten und Exporten markiert. Validierung gegen PhysioNet:
  [docs/validation.md](docs/validation.md).
- Kommandozeile für Skripte.

## Schnellstart

```bash
# macOS / Linux
./scripts/setup.sh
uv run checkmate-pulsbit-ecg-gui
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
uv run checkmate-pulsbit-ecg-gui
```

Einzelheiten, Bluetooth-Freigaben und Fehlerbehebung: [docs/ANLEITUNG.md](docs/ANLEITUNG.md).

macOS-App (`dist/Checkmate Pulsbit ECG.app` und ein DMG; ad-hoc signiert, nicht notarisiert, für die Architektur
des bauenden Macs):

```bash
./scripts/build_macos.sh
```

Windows: Zu jedem Versions-Tag baut GitHub Actions `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` und hängt es an das
Release (entpacken, `Checkmate Pulsbit ECG.exe` starten; nicht signiert, daher fragt SmartScreen einmal: „Weitere Informationen“ → „Trotzdem ausführen“).

## Stand

| Teil | Stand |
|---|---|
| USB- und Bluetooth-Protokoll, Dateiformate | fertig, am Gerät getestet (macOS) |
| Archiv, Personen, Zuordnungshistorie, Backups | fertig |
| Filter, Exporte, PDF-Berichte | fertig |
| Oberfläche (PySide6/Qt) | erste Fassung |
| Windows | läuft in der CI; **mit dem Gerät noch nicht getestet** |
| Aufnahmen mit 60 s / 5 min | unterstützt, noch nicht mit echter Aufnahme geprüft |
| Analyse-Schnittstelle | geplant |

## Aufbau des Repositorys

| Pfad | Inhalt |
|---|---|
| `src/checkmate_pulsbit_ecg/` | Programm (protocol, device, archive, dsp, export, gui) |
| `tests/` | Tests (nur künstliche Daten) |
| `protocol/` | **eigenständige** Dokumentation von Gerät, Protokollen und Dateiformaten – für alle, die eigene Software schreiben |
| `docs/` | Anleitung (DE/EN), Anforderungen |
| `scripts/` | Einrichtungsskripte für macOS/Linux und Windows |
| `tools/` | Entwicklerwerkzeuge (Übersetzungen) |

## Datenschutz

Aufnahmen sind Gesundheitsdaten. Das Programm speichert sie nur lokal. Echte Gerätedaten nie in ein Repository einchecken;
die Tests verwenden künstliche Daten.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE). Die Dokumentation in `protocol/` gehört zum Repository und steht unter derselben Lizenz.
