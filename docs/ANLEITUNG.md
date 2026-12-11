# Anleitung

[English](GUIDE.md)

> **Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose.**
> Gerätebefunde und automatische Analysen sind nur Hinweise. Bei Beschwerden wenden Sie sich an eine Ärztin oder einen Arzt.

> **Mit „Vibe Coding“ erstellt.** Dieses Programm wurde weitgehend von einem KI-Programmierassistenten (Claude Code von
> Anthropic) geschrieben, angeleitet von einem Menschen, der es am echten Gerät getestet hat. Es ist durch automatische
> Tests abgesichert, kann aber Fehler enthalten – auch deshalb sind seine Ergebnisse nur Hinweise.

Diese Anleitung ist auch im Programm eingebaut: Werkzeugleiste **Hilfe** oder **F1**.

**Inhalt:** [1 Überblick](#1-überblick) · [2 Installation](#2-installation) · [3 Erster Start](#3-erster-start) ·
[4 Gerät auslesen](#4-gerät-auslesen) · [5 Personen](#5-personen-und-zuordnung) ·
[6 Ansehen](#6-aufnahmen-ansehen) · [7 Automatische Analyse](#7-automatische-analyse-hinweis-keine-diagnose) ·
[8 PDF-Bericht](#8-pdf-bericht) · [9 Export](#9-export) · [10 Einstellungen](#10-einstellungen-und-backups) ·
[11 Tastenkürzel](#11-tastenkürzel) · [12 Kommandozeile](#12-kommandozeile) ·
[13 Fragen und Fehlerbehebung](#13-fragen-und-fehlerbehebung) · [14 Entwicklung](#14-entwicklung)

## 1. Überblick

![Hauptfenster](images/de/main.png)

Das Hauptfenster hat vier Bereiche:

| Bereich | Zweck |
|---|---|
| **Werkzeugleiste** (oben) | Gerät auslesen, Bericht, Export, Analyse, Verlauf, große EKG-Ansicht, Personen, Einstellungen, Hilfe, Über |
| **Auswahl** (links) | nach Person und Zeitraum filtern; **Kalender** zum Auswählen einzelner Tage |
| **Liste** (rechts) | die Aufnahmen zur Auswahl, älteste zuerst; Messwerte und Befund des Geräts |
| **EKG-Bereich** (unten) | Filter- und Papier-Einstellungen, Angaben, automatische Analyse (einklappbar); Reiter EKG / Mittelwertschlag / Rhythmus |

Die Trennlinie zwischen Liste und EKG-Bereich lässt sich verschieben. Alle Daten liegen in einem lokalen Archiv auf
Ihrem Rechner; nichts wird irgendwohin gesendet.

## 2. Installation

### Fertiges Programm

- **Windows 10/11 (64 Bit):** `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` unter
  [Releases](https://github.com/cgdd-code/checkmate-pulsbit-ecg/releases) herunterladen, entpacken und
  `Checkmate Pulsbit ECG.exe` starten. Das Programm ist nicht signiert: SmartScreen fragt einmal – „Weitere
  Informationen“ → „Trotzdem ausführen“. Ein Treiber ist nicht nötig; das Gerät ist ein Standard-HID-Gerät, Bluetooth
  läuft über den Windows-Bluetooth-Stack.
- **macOS 12 oder neuer (Apple Silicon):** `checkmate-pulsbit-ecg-X.Y.Z-macos-arm64.dmg` aus denselben Releases
  herunterladen, öffnen und die App in „Programme“ ziehen. Sie ist nur ad-hoc signiert, nicht notarisiert: beim ersten
  Start Systemeinstellungen → Datenschutz & Sicherheit → **Dennoch öffnen** (ältere macOS: Rechtsklick → **Öffnen**).
  Für Intel-Macs die App selbst mit `./scripts/build_macos.sh` bauen.

### Aus dem Quellcode

Voraussetzungen: Git und [uv](https://docs.astral.sh/uv/) (die Einrichtungsskripte installieren uv, falls es fehlt).

```bash
# macOS / Linux
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
./scripts/setup.sh          # uv, Python 3.12, Abhängigkeiten; führt die Tests aus
uv run checkmate-pulsbit-ecg-gui
```

```powershell
# Windows (PowerShell)
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
uv run checkmate-pulsbit-ecg-gui
```

Manuell auf jedem System: `uv sync --extra gui --extra analysis` (`analysis` = NeuroKit2, optional).
Für USB bringt das Python-Paket `hidapi` seine eigene Bibliothek mit; `hidapi` aus Homebrew ist nicht nötig.

## 3. Erster Start

- Den Hinweis „experimentelle Software, kein Medizinprodukt“ bestätigen. Er bleibt in der Statusleiste, auf jeder
  Berichtsseite und in jedem Export sichtbar.
- Die Sprache folgt dem System; umstellen unter **Einstellungen → Sprache** (wirkt nach einem Neustart).
- **Archivordner:** macOS `~/Library/Application Support/checkmate-pulsbit-ecg`, Windows
  `%LOCALAPPDATA%\checkmate-pulsbit-ecg`. Er enthält die Datenbank, die unveränderten Originaldateien und die Backups.
  Ein Archiv der Vorgängerversion („ekg-archiv“) wird automatisch übernommen (kopiert); der alte Ordner bleibt unverändert.

## 4. Gerät auslesen

![Zeichnung des Checkme Plus](images/device.png)

**Unterstütztes Gerät:** nur das **Checkme Plus** – das Hand-EKG mit Farbdisplay, runder Daumen-Elektrode rechts und
Ein/Aus-Taste darüber (USB-Gerätetyp 53, Bluetooth-Name `Pulsebit NNNN`). Andere Checkme- oder Pulsebit-Modelle werden
nicht unterstützt.

Das Programm **liest** nur vom Gerät. Einzige Ausnahme ist das Stellen der Geräteuhr, und nur nach Ihrer Bestätigung.
Aufnahmen, die schon im Archiv sind, werden übersprungen – Sie können also beliebig oft auslesen.

### Bluetooth

1. Am Gerät Bluetooth einschalten. Die Hersteller-App auf dem Handy trennen, falls sie verbunden ist.
2. **Über Bluetooth auslesen** klicken. Das Programm fragt, ob zusätzlich die Geräteuhr auf die Rechnerzeit gestellt
   werden soll.
3. Das Programm sucht `Pulsebit …`, verbindet sich (ohne Pairing) und lädt die neuen Aufnahmen. Ein Fortschrittsfenster
   zeigt jede Datei.

macOS fragt einmal nach der Bluetooth-Freigabe für das Programm (bzw. das Terminal). Ohne Freigabe lautet die Meldung
„Bluetooth device is turned off“.

### USB

1. Kabel direkt anschließen (kein Hub). Zuerst **Über USB auslesen** klicken, dann am Gerät den **USB-Modus** einschalten.
2. Das Programm wartet, bis das Gerät antwortet, und liest alles in einem Durchgang.
3. Nach jeder Sitzung verlässt das Gerät den USB-Modus. Für ein weiteres Auslesen den USB-Modus erneut einschalten.

Nach dem Auslesen werden neue Aufnahmen automatisch analysiert (abschaltbar unter **Einstellungen**).

## 5. Personen und Zuordnung

- Die Gerätebenutzer A und B werden automatisch als „Benutzer A“ / „Benutzer B“ angelegt. Unter **Personen**
  umbenennen – z. B. mit den echten Namen der Menschen, die das Gerät benutzen.
- Aufnahmen aus dem Ein-Benutzer-Betrieb sind zunächst „nicht zugeordnet“. Markieren (Umschalt/Strg für mehrere),
  Rechtsklick → **… zuordnen zu**. Eine Begründung ist möglich.
- Falsch zugeordnete Aufnahmen werden genauso umgehängt. **Zuordnungshistorie** (Rechtsklick) zeigt jede Änderung mit
  Zeit und Begründung; die ursprüngliche Zuordnung des Geräts bleibt immer erhalten.

## 6. Aufnahmen ansehen

### Liste und Kalender

![Kalender mit gewählten Tagen](images/de/calendar.png)

- **Person** und **Zeitraum** schränken die Liste ein.
- **Nur:** zeigt nur Aufnahmen mit nicht regelmäßigem Gerätebefund, mit Analyse-Hinweis (beliebig, unregelmäßiger
  Rhythmus/Vorhofflimmern, Extrasystolen, langsame oder schnelle Herzfrequenz), mit Notiz oder einem bestimmten
  Symptom. **HF** begrenzt die Herzfrequenz des Geräts auf einen Bereich. Zusammen mit **Bericht → Alle Aufnahmen der
  Liste** ergibt das z. B. „alle auffälligen Aufnahmen der letzten drei Monate“ für die Ärztin oder den Arzt.
- **Kalender:** Tage mit Aufnahmen sind rot hinterlegt und fett. Tage anklicken, um sie auszuwählen – gewählte Tage
  bekommen einen **grünen Haken** und Rahmen, die Liste zeigt nur noch diese Tage. Erneutes Klicken hebt die Wahl auf;
  **Tagesauswahl aufheben** entfernt alle. Beim Darüberfahren erscheint die Zahl der Aufnahmen. Heute ist dünn blau
  umrandet.
- Der kleine Pfeil vor dem Kalendertitel klappt den Kalender zu einer Zeile zusammen: „Kalenderauswahl: X Tage
  angewählt“; die Auswahl filtert die Liste weiter. Die Einstellung bleibt erhalten.
- Die Liste zeigt Datum/Uhrzeit, Dauer, Person, Gerätebenutzer, Herzfrequenz, Ableitung, Elektroden, Ihre **Notiz**
  und den **Gerätebefund** (Auffälligkeiten in Rot), älteste zuerst.

### Große EKG-Ansicht und Blättern

![Große EKG-Ansicht](images/de/large.png)

- **Große EKG-Ansicht** (Werkzeugleiste, Strg+L, unter macOS Cmd+L) blendet Auswahl, Kalender und Liste aus; das EKG
  füllt das Fenster. Nochmals drücken schaltet zurück. Die Einstellung bleibt erhalten.
- **◀ / ▶** links in der Filterleiste (Alt+← / Alt+→) blättern zur vorherigen/nächsten Aufnahme der Liste – auch in
  der großen Ansicht.

### EKG-Papier und Messzirkel

- Das EKG erscheint auf Millimeterpapier mit Eichzacke. **Papier:** 25 oder 50 mm/s (eine Zeile = 10 bzw. 5 s) und
  5, 10 oder 20 mm/mV; **Umdrehen** stellt die Kurve auf den Kopf (z. B. bei vertauschten Elektroden). Die Einstellung
  bleibt erhalten und gilt auch für PDF-Berichte.
- **Messzirkel:** mit der Maus auf dem EKG ziehen. Die Linie zeigt die Zeit (ms) und die daraus folgende Frequenz
  (/min) – z. B. von einer R-Zacke zur nächsten – sowie den Spannungsunterschied (mV). Klick oder Esc entfernt ihn.
- **Angaben ein/aus:** Der kleine Pfeil links neben den Angaben (Strg+I) klappt Gerätewerte und Analyse zu einer
  Zeile zusammen: Datum, Person, Dauer, Herzfrequenz, QRS, QTc, Gerätebefund, Analyse-Hinweis und Notiz. Mit der Maus
  darüber erscheint die ganze Zeile. Die Einstellung bleibt erhalten.
- Über dem Papier zeigt die **Übersichtszeile** die ganze Aufnahme; der blaue Rahmen ist der sichtbare Teil, ein
  Klick springt dorthin (praktisch bei 5-Minuten-Aufnahmen).
- **An Fensterbreite anpassen** (Standard) nutzt die volle Breite; ausgeschaltet gilt der **Zoom**-Regler
  (100 % ≈ Echtgröße).
- **R-Zacken markieren** zeigt die von der automatischen Analyse gefundenen Schläge als kleine Dreiecke.

### Mittelwertschlag und Rhythmus

Die Reiter unter den Angaben schalten zwischen **EKG**, **Mittelwertschlag** und **Rhythmus** um. Beide Grafiken
nutzen die R-Zacken der automatischen Analyse; ohne Analyse bleiben sie leer.

![Mittelwertschlag](images/de/median.png)

- **Mittelwertschlag:** alle Schläge an der R-Zacke ausgerichtet und übereinandergelegt (grau), der Median der
  normalen Schläge schwarz, Extrasystolen orange. P-Welle, QRS, ST-Strecke und T-Welle sind so viel besser zu sehen
  als im einzelnen, verrauschten Schlag. Raster: 1 kleines Kästchen = 40 ms × 0,1 mV.

![Rhythmus-Grafiken](images/de/rhythm.png)

- **Tachogramm:** Herzfrequenz jedes einzelnen Schlags über die Zeit – zeigt Pausen, Extrasystolen und Wechsel.
- **Poincaré-Diagramm:** jeder RR-Abstand gegen den nächsten. Ein regelmäßiger Rhythmus bildet eine enge Wolke auf der
  Diagonale, ein unregelmäßiger (wie bei Vorhofflimmern) eine breite Wolke, Extrasystolen getrennte Inseln (orange).
  SD1/SD2 messen die kurz- und langfristige Streuung.
- **RR-Abstände:** Verteilung der Schlagabstände.

### Notizen und Symptome

**Notiz …** (rechts neben den Papier-Einstellungen, Strg+N, oder Rechtsklick in der Liste) hält Symptome und
Situation fest – Herzstolpern, Herzrasen, Schwindel, Brustschmerz, Atemnot, in Ruhe, nach Belastung, nach Medikament,
Routinekontrolle – und freien Text. Notizen erscheinen in der Liste, bei den Angaben, in PDF-Berichten und Exporten und
lassen sich im Filter **Nur:** nutzen. Was Sie während einer Aufnahme gespürt haben, ist für die Ärztin oder den Arzt
oft so wichtig wie die Kurve selbst.

### Verlauf und Vergleich

![Verlauf](images/de/trend.png)

- **Verlauf …** (Werkzeugleiste, Strg+T) zeigt die Aufnahmen der aktuellen Liste über die Zeit: Herzfrequenz, QTc,
  QRS und ST (Gerätewerte) sowie RMSSD (Analyse). Rote Punkte haben einen Analyse-Hinweis oder einen nicht
  regelmäßigen Gerätebefund, Ringe kennzeichnen Notizen/Symptome. Ein Klick auf einen Punkt zeigt die Aufnahme im
  Hauptfenster. Für den Verlauf einer Person zuerst die Person wählen.
- **Vergleichen …** (zwei Aufnahmen markieren, Rechtsklick) zeigt beide Kurven untereinander auf gleichem Papier, jede
  mit eigenem Messzirkel, und darunter ihre Mittelwertschläge übereinander – z. B. heute gegen letzten Monat.

![Vergleich zweier Aufnahmen](images/de/compare.png)

### Filter

Die Originaldaten ändern sich nie; Filter wirken nur auf die Anzeige (und, wenn gewählt, auf Berichte und Exporte).

| Profil | Wirkung |
|---|---|
| **Roh** | ungefiltert, genau wie aufgezeichnet |
| **Monitor** | Hochpass 0,5 Hz, Tiefpass 40 Hz, Netzfilter 50 Hz – ruhige Grundlinie, gut für den Rhythmus |
| **Diagnostisch** | Hochpass 0,05 Hz, Tiefpass 100 Hz, Netz 50 Hz – erhält die Form der ST-Strecke |
| **Benutzerdefiniert** | beliebige Kombination aus Hochpass, Median-Grundlinie, Tiefpass, Netzfilter (50/60 Hz) und Glättung |

Alle Filter sind nullphasig (keine zeitliche Verschiebung der Wellen).

## 7. Automatische Analyse (Hinweis, keine Diagnose)

**Analyse …** (Werkzeugleiste oder Rechtsklick) rechnet die Analyse-Engines für die markierten Aufnahmen, alle
Aufnahmen der Liste oder das ganze Archiv. Die Ergebnisse werden zusätzlich zur Aufnahme gespeichert, mit Engine-Name,
Version und Parametern; die Aufnahme selbst bleibt unverändert.

![Analyse-Dialog](images/de/analysis.png)

| Engine | Was sie macht |
|---|---|
| **Checkmate Basic** (eigene Engine) | R-Zacken, Signalqualität, Herzfrequenz, RR-Statistik, Herzfrequenzvariabilität (SDNN, RMSSD, pNN50; LF/HF nur bei 5-Minuten-Aufnahmen) und die Rhythmus-Hinweise unten |
| **NeuroKit2** (Fremdprojekt, MIT-Lizenz) | dieselben Rhythmusregeln auf eigener R-Zacken-Erkennung, dazu QRS, QT, QTc und PR aus der P/QRS/T-Abgrenzung |

Zuerst läuft eine **Prüfung der Signalqualität** (Nulllinie, Übersteuerung, zu wenige Schläge, unplausible Abstände,
Rauschen). Reicht die Qualität nicht, gibt es keine Rhythmus-Hinweise – dann mit gutem Elektrodenkontakt neu messen.

| Hinweis | Bedeutung |
|---|---|
| Unregelmäßiger Rhythmus – Muster vereinbar mit Vorhofflimmern | die Schlagabstände schwanken unregelmäßig über die ganze Aufnahme |
| Vorzeitige Schläge (Extrasystolen) (n) | einzelne Schläge kommen deutlich zu früh, danach folgt eine Pause |
| Langsame / schnelle Herzfrequenz | mittlere Herzfrequenz unter 50 bzw. über 100 pro Minute |
| Keine Rhythmusauffälligkeit erkannt | nichts von oben in dieser Aufnahme |

**Grenzen:** Eine Ableitung mit Handelektroden ist kein 12-Kanal-EKG. Die Intervalle (QRS, QT, PR) von NeuroKit2 sind
bei Handelektroden unsicher – mit den Gerätewerten vergleichen. Die Grenzen jedes Schlags werden auf Plausibilität
geprüft; sind zu wenige Schläge plausibel oder streuen die QRS-Breiten zu stark, zeigt NeuroKit2 **keine** Intervalle
(„–“) statt einer falschen Zahl. Gegenüber von Hand abgegrenzten Referenzdaten liegt die QRS-Breite im Mittel etwa
20 ms daneben. Herzfrequenzvariabilität aus 30-s-Aufnahmen ist nur
orientierend. In den öffentlichen PhysioNet-Datenbanken fand die eigene Engine 99 % der Schläge und erkannte 95 % der
Abschnitte mit Vorhofflimmern, meldete aber auch 16 % der Abschnitte ohne Vorhofflimmern – siehe
[Validierung](validation.md). Ein Hinweis ist ein Anlass, die Aufnahme einer Ärztin oder einem Arzt zu zeigen, kein
Ergebnis.

## 8. PDF-Bericht

![Erste Seite eines ausführlichen Berichts](images/de/report.png)

**Bericht (PDF) …** erstellt einen Bericht für die Ärztin oder den Arzt (A4 quer, im Originalmaßstab):

- **Ausführlich:** Kopf mit Zeiten, Person, Gerät, Ableitung, Messwerten und Befund des Geräts, automatischer Analyse,
  dann die vollständige Kurve (30 s = 1 Seite, 5 min = 5 Seiten).
- **Kompakt:** eine Zeile und die ersten 10 s je Aufnahme – gut für viele Aufnahmen.
- **Verlauf:** Diagramme und Tabelle der Messwerte über die Zeit; lässt sich auch an die anderen Varianten anhängen.
- Option beim ausführlichen Bericht: je Aufnahme eine zusätzliche Seite mit **Mittelwertschlag und Rhythmus-Grafiken**.
- Papiervorschub, Verstärkung und „Umdrehen“ folgen der Einstellung im Hauptfenster; Notizen stehen im Kopf.

Gespeicherte Analyse-Ergebnisse und R-Zacken-Markierungen kommen mit in den Bericht; abschaltbar. Mit **100 % /
tatsächlicher Größe** drucken – dann gilt 25 mm = 1 s und die Eichzacke ist 10 mm = 1 mV.

## 9. Export

**Exportieren …** schreibt einen Ordner mit den gewählten Formaten, für die markierten Aufnahmen, alle der Liste oder
das ganze Archiv:

| Format | Inhalt |
|---|---|
| Original | die Gerätedateien unverändert (wieder einlesbar) |
| CSV | Zeit (s), Rohwert und Spannung (mV); Schlagliste `csv/<name>_beats.csv` |
| JSON | alle Metadaten, Messwerte, Befund, `automatic_analysis` |
| EDF+ | für EDF-Betrachter (z. B. EDFbrowser); Analyse als Annotationen |
| WFDB | PhysioNet-Format; Schläge als Annotationsdatei `wfdb/<name>.qrs` |

Der Anzeigefilter kann angewendet werden (nicht auf Originale). Jeder Export enthält `LIESMICH.txt` und
`export_manifest.json` mit Programmversion und Hinweisen.

## 10. Einstellungen und Backups

| Einstellung | Bedeutung |
|---|---|
| Aufbewahrte Datenbank-Backups | bei jedem Start wird gesichert (Ordner `backups`); Standard 10, 0 = aus |
| Sprache | Systemsprache, Deutsch oder Englisch (nach Neustart) |
| Automatische Analyse | neue Aufnahmen direkt nach dem Auslesen analysieren |
| Archivordner | zur Information, z. B. für eigene Sicherungen |

## 11. Tastenkürzel

Unter macOS Cmd statt Strg.

| Taste | Aktion |
|---|---|
| F1 | Hilfe |
| Strg+L | große EKG-Ansicht ein/aus |
| Strg+T | Verlauf |
| Strg+N | Notiz zur gewählten Aufnahme |
| Strg+I | Angaben ein/aus |
| Esc | Messzirkel entfernen |
| Alt+← / Alt+→ | vorherige / nächste Aufnahme |
| Strg+P | Bericht (PDF) |
| Strg+E | Export |
| Umschalt/Strg + Klick | mehrere Aufnahmen markieren |

## 12. Kommandozeile

```bash
uv run checkmate-pulsbit-ecg --help
uv run checkmate-pulsbit-ecg read --usb
uv run checkmate-pulsbit-ecg list
uv run checkmate-pulsbit-ecg export --all --out ~/Desktop/ekg-export
uv run checkmate-pulsbit-ecg report --all --variant trend --out ~/Desktop/verlauf.pdf
uv run checkmate-pulsbit-ecg analyze --all                     # alle installierten Engines, nur fehlende Ergebnisse
uv run checkmate-pulsbit-ecg analyze --all --engine neurokit2 --force
```

Das gebaute Programm prüft sich mit `--selftest` selbst (Bibliotheken, Übersetzungen, Hilfe, Analyse-Engines).

## 13. Fragen und Fehlerbehebung

| Problem | Lösung |
|---|---|
| USB: Programm wartet ständig | USB-Modus am Gerät eingeschaltet? Kabel direkt angeschlossen (kein Hub)? Nach einer beendeten Sitzung den USB-Modus erneut einschalten. |
| USB unter Windows: Gerät nicht gefunden | Windows sieht das Gerät nur, solange der **USB-Modus** an ist. Dann erscheint es im Geräte-Manager unter „Eingabegeräte (Human Interface Devices)“, ohne Treiber. Erscheint es gar nicht, ein anderes Kabel (manche laden nur) oder einen anderen USB-Anschluss probieren. Ein anderes Programm (Hersteller-Software) kann das Gerät belegen – schließen. |
| Bluetooth: „turned off“ unter macOS | Systemeinstellungen → Datenschutz & Sicherheit → Bluetooth: das Programm (bzw. Terminal) erlauben. |
| Bluetooth: Gerät nicht gefunden | Bluetooth am Gerät aktiv? Hersteller-App auf dem Handy getrennt? |
| Windows: SmartScreen-Warnung | Das Programm ist nicht signiert: „Weitere Informationen“ → „Trotzdem ausführen“. |
| macOS: „kann nicht geöffnet werden“ | Systemeinstellungen → Datenschutz & Sicherheit → **Dennoch öffnen** (ältere macOS: Rechtsklick auf die App → **Öffnen**), nur einmal. |
| Erste Analyse dauert etwas | NeuroKit2 lädt beim ersten Mal seine Bibliotheken; danach geht es schnell. |
| Keine Rhythmus-Hinweise | Die Signalqualität reichte nicht (steht in der Analysezeile). Mit ruhigem Kontakt neu messen. |
| Ungewöhnliche Dauer / „5-Minuten-Aufnahme ohne Kabel“ | Nur ein Hinweis; die Aufnahme wird trotzdem importiert. |
| Wo liegen meine Daten? | Siehe **Einstellungen → Archivordner**. Diesen Ordner für eine eigene Sicherung kopieren. |

## 14. Entwicklung

Siehe [AGENTS.md](../AGENTS.md), [TRANSLATING.md](../TRANSLATING.md) und [protocol/](../protocol/README.de.md).
Die Bilder dieser Anleitung entstehen aus künstlichen Daten mit `uv run python tools/make_screenshots.py`.
