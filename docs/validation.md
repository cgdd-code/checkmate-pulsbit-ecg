# Validierung der Analyse-Engines

Erzeugt mit `tools/validate_engines.py` gegen öffentliche PhysioNet-Datenbanken (Open Data Commons Attribution;
Daten werden nur gelesen, nichts davon liegt im Repository). Die Ergebnisse der Engines sind **Hinweise, keine
Diagnose**; diese Zahlen beschreiben nur, wie gut die Verfahren auf diesen Referenzdaten arbeiten.

- **mitdb** – MIT-BIH Arrhythmia Database (Moody & Mark 2001), Ableitung MLII, 360 → 250 Hz, 30-s-Abschnitte wie am
  Gerät, Toleranz ±150 ms. Se = Anteil gefundener Referenzschläge, PPV = Anteil richtiger Funde.
- **afdb** – MIT-BIH Atrial Fibrillation Database, 250 Hz, Kanal ECG1, jeder 10. 30-s-Abschnitt. Ein Abschnitt
  gilt als AF, wenn ≥ 50 % in „(AFIB“ liegen. Abschnitte mit unzureichender Signalqualität bekommen keine
  Rhythmus-Hinweise und zählen nicht in Se/Sp (Anteil separat ausgewiesen).

Einschränkungen: Holter-Ableitungen (MLII, Brustwand) unterscheiden sich von Ableitung I/II mit Handelektroden; die
Zahlen sind daher nur ein Anhaltspunkt für Aufnahmen des Checkme Plus.

### mitdb – 2026-12-10

Abschnitte 30 s, Datensätze: 48 (alle), Laufzeit 279 s

| Engine | Abschnitte | Qualität ok | Schläge | Se | PPV |
|---|---|---|---|---|---|
| Checkmate Basic 1.0.0 | 2880 | 98.78 % | 108404 | 99.14 % | 99.08 % |
| NeuroKit2 0.3.0+adapter1 | 2880 | 97.57 % | 108404 | 98.25 % | 97.97 % |

### afdb – 2026-12-10

Abschnitte 30 s, Datensätze: 23 (alle), Laufzeit 2078 s

| Engine | Abschnitte | verworfen (Qualität) | AF-Se | AF-Sp | PPV |
|---|---|---|---|---|---|
| Checkmate Basic 1.0.0 | 2816 | 3.66 % | 95.23 % | 83.71 % | 78.66 % |
| NeuroKit2 0.3.0+adapter1 | 2816 | 28.34 % | 94.87 % | 80.46 % | 71.26 % |

### Einordnung (0.6.0)

- R-Zacken: Die eigene Engine erreicht auf MIT-BIH je rund 99 % Se und PPV in 30-s-Abschnitten; schwierig sind
  breite, mehrförmige Extrasystolen und starkes Rauschen (Datensätze 203, 208, 105).
- Vorhofflimmern-Hinweis: Die Sensitivität ist hoch (≈ 95 %). Die Spezifität (≈ 84 %) zeigt aber, dass andere
  unregelmäßige Rhythmen (häufige Extrasystolen, Vorhofflattern mit wechselnder Überleitung) den Hinweis ebenfalls
  auslösen. Der Hinweis heißt deshalb „unregelmäßiger Rhythmus – Muster vereinbar mit Vorhofflimmern“ und ist ein
  Anlass zur ärztlichen Abklärung, keine Diagnose.
- NeuroKit2 verwirft auf AFDB deutlich mehr Abschnitte wegen Signalqualität (zusätzliche Prüfung nach Zhao 2018).
- Nächster Schritt: Schwellen des AF-Hinweises mit CinC 2017 (einkanalig, 9–60 s) nachjustieren; jede Änderung
  erhöht die Engine-Version.
