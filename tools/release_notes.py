"""Gibt den CHANGELOG-Abschnitt einer Version aus (für GitHub-Releases). Aufruf: release_notes.py 0.6.0"""

import re
import sys
from pathlib import Path

version = sys.argv[1].lstrip("v")
text = Path(__file__).resolve().parent.parent.joinpath("CHANGELOG.md").read_text(encoding="utf-8")
m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.S | re.M)
body = m.group(1).strip() if m else f"Version {version}"
disclaimer = ("Experimental software – not a medical device – not a medical diagnosis. "
              "Not affiliated with the owners of the trademarks “Checkme”, “Pulsebit” and “ViHealth”.")
sys.stdout.reconfigure(encoding="utf-8")
print(f"{body}\n\n**Windows:** unzip, run `Checkmate Pulsbit ECG.exe`. The program is not signed: SmartScreen → "
      f"“More info” → “Run anyway”.\n\n_{disclaimer}_")
