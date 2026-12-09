# Übersetzen / Translating

Die Oberfläche ist im Quelltext englisch; Deutsch ist die erste Übersetzung. Weitere Sprachen brauchen **keine Code-Änderung**.
*The UI source language is English; German is the first translation. New languages need no code changes.*

## Neue Sprache / New language

```bash
uv sync --extra gui
uv run python tools/update_translations.py fr        # legt src/checkmate_pulsbit_ecg/i18n/checkmate_pulsbit_ecg_fr.ts an
uv run pyside6-linguist src/checkmate_pulsbit_ecg/i18n/checkmate_pulsbit_ecg_fr.ts   # übersetzen, speichern
uv run python tools/update_translations.py fr        # erzeugt checkmate_pulsbit_ecg_fr.qm
```

Die Sprache wird unter **Einstellungen → Sprache** gewählt (oder automatisch nach der Systemsprache).
Neue Sprachen erscheinen dort, sobald sie in `SettingsDialog` eingetragen sind; bis dahin über die Systemsprache.

## Hinweise / Notes

- `%1`, `%2`, `%n` sind Platzhalter und müssen erhalten bleiben.
- Der Hinweis „Experimental software – not a medical device – not a medical diagnosis.“ muss sinngemäß und
  deutlich übersetzt werden (rechtlicher Hinweis).
- Ableitungsnamen (Lead I, Lead II, Chest Lead) zeigt das Gerät englisch an; sie bleiben unübersetzt.
- Nach Änderungen an Texten im Code: `uv run python tools/update_translations.py` und fehlende Übersetzungen ergänzen.
  Ein Test prüft, dass die deutsche Übersetzung vollständig ist.
