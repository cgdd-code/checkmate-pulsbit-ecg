"""Übersetzungsdateien aktualisieren.

    uv run python tools/update_translations.py          # alle vorhandenen Sprachen
    uv run python tools/update_translations.py fr       # neue Sprache anlegen (checkmate_pulsbit_ecg_fr.ts)

1. pyside6-lupdate sammelt alle Texte aus src/checkmate_pulsbit_ecg/gui/*.py in i18n/checkmate_pulsbit_ecg_<lang>.ts
2. Übersetzen mit Qt Linguist (pyside6-linguist) oder einem Texteditor
3. pyside6-lrelease erzeugt die .qm-Dateien, die das Programm lädt
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "src" / "checkmate_pulsbit_ecg" / "i18n"
SOURCES = sorted(str(p) for p in (ROOT / "src" / "checkmate_pulsbit_ecg" / "gui").glob("*.py"))


def main(argv: list[str]) -> int:
    langs = argv or sorted(p.stem.removeprefix("checkmate_pulsbit_ecg_") for p in I18N.glob("checkmate_pulsbit_ecg_*.ts"))
    for lang in langs:
        ts = I18N / f"checkmate_pulsbit_ecg_{lang}.ts"
        subprocess.run(["pyside6-lupdate", *SOURCES, "-ts", str(ts), "-source-language", "en",
                        "-target-language", lang, "-no-obsolete"], check=True)
        subprocess.run(["pyside6-lrelease", str(ts)], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
