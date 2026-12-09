"""EKG-Archiv (Arbeitstitel).

Experimentelle Software, kein Medizinprodukt, keine ärztliche Diagnose.
Liest Einkanal-EKGs eines Checkme-Plus-Geräts (USB-Gerätetyp 53, BLE-Name "Pulsebit …")
über USB-HID oder Bluetooth LE aus und archiviert sie lokal.

Protokoll- und Formatbelege: Projekt ``analyse-ekg``, docs/00–07.
"""

__version__ = "0.1.0.dev0"

# Name und Projekt-URL stehen nur hier (Arbeitstitel, docs/07 R-NAM-1).
APP_NAME = "EKG-Archiv"
APP_ID = "ekg-archiv"
PROJECT_URL = "https://github.com/PLATZHALTER/ekg-archiv"

DISCLAIMER_DE = "Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose."
DISCLAIMER_EN = "Experimental software – not a medical device – not a medical diagnosis."
