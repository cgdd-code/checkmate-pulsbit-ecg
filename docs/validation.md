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

### qtdb – 2026-12-11 (Intervalle, NeuroKit2)

QT Database (Laguna et al. 1997), 250 Hz, manuelle Abgrenzung `q1c`, Kanal 1, 30-s-Abschnitt um die annotierten
Schläge; je Aufnahme Median gegen Median. Laufzeit 81 s.

| Engine | Wert | Aufnahmen mit Wert | Abweichung (Mittel) | mittlerer Fehler | Fehler > 40 ms |
|---|---|---|---|---|---|
| NeuroKit2 0.3.0+adapter1 (dwt) | QRS | 90 / 103 | +82.4 ms | 87.2 ms | 66 |
| NeuroKit2 0.3.0+adapter1 (dwt) | QT | 88 / 101 | +26.2 ms | 85.3 ms | 60 |
| NeuroKit2 0.3.0+adapter1 (dwt) | PR | 96 / 97 | −78.7 ms | 82.0 ms | 72 |
| NeuroKit2 0.3.0+adapter2 | QRS | 84 / 103 | −21.3 ms | 22.7 ms | 11 |
| NeuroKit2 0.3.0+adapter2 | QT | 80 / 101 | −11.6 ms | 32.4 ms | 19 |
| NeuroKit2 0.3.0+adapter2 | PR | 78 / 97 | −10.8 ms | 21.4 ms | 9 |

- Adapter 1 nutzte die Abgrenzung „dwt“: Bei 250 Hz lag der QRS-Beginn oft in der P-Welle (R-Beginn vor P-Ende),
  daher QRS und QT zu lang, PR zu kurz. Aufgefallen an einer Geräteaufnahme: Gerät QRS 95 ms, NeuroKit2 168 ms.
- Adapter 2 nutzt „prominence“ und prüft jede Schlaggrenze (QRS 40–200 ms, höchstens 120 ms von der R-Zacke, R-Beginn
  nach P-Ende); bei weniger als 50 % plausiblen Schlägen oder einer QRS-Streuung (IQR) über 40 ms gibt es keine
  Intervalle. Die QRS-Breite wird im Mittel etwa 20 ms zu schmal gemessen. An der genannten Geräteaufnahme: QRS 92 ms,
  QT 384 ms (Gerät 95 / 385 ms).
- Die R-Zacken-Erkennung ist unverändert; die Zahlen für mitdb und afdb gelten weiter.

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
