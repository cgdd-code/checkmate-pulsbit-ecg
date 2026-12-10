"""Checkmate Pulsbit ECG.

Liest Einkanal-EKGs des Geräts „Checkme Plus“ (USB-Gerätetyp 53 „Pulsebit EX“, Bluetooth-Name „Pulsebit ####“)
über USB-HID oder Bluetooth LE aus, archiviert sie lokal und erstellt Exporte und PDF-Berichte.

Experimentelle Software, kein Medizinprodukt, keine ärztliche Diagnose.
Unabhängiges Projekt ohne Verbindung zu den Inhabern der Marken „Checkme“ und „Pulsebit“.

Protokoll- und Formatbeschreibung: ``protocol/`` im Repository.
"""

__version__ = "0.6.0"

# Name und Projekt-URL stehen nur hier.
APP_NAME = "Checkmate Pulsbit ECG"
APP_ID = "checkmate-pulsbit-ecg"
PROJECT_URL = "https://github.com/cgdd-code/checkmate-pulsbit-ecg"

# Frühere Bezeichnung (bis v0.4.0); für die Übernahme von Archiv und Einstellungen.
LEGACY_APP_ID = "ekg-archiv"

DISCLAIMER_DE = "Experimentelle Software – kein Medizinprodukt – keine ärztliche Diagnose."
DISCLAIMER_EN = "Experimental software – not a medical device – not a medical diagnosis."

TRADEMARK_DE = (
    "„Checkme“, „Pulsebit“ und „ViHealth“ sind Marken ihrer jeweiligen Inhaber. Dieses Projekt ist unabhängig und "
    "steht in keinerlei Verbindung zu den Markeninhabern oder Herstellern; es wird von ihnen weder unterstützt noch geprüft."
)
TRADEMARK_EN = (
    "“Checkme”, “Pulsebit” and “ViHealth” are trademarks of their respective owners. This project is independent and "
    "has no affiliation whatsoever with the trademark owners or manufacturers; it is not endorsed or reviewed by them."
)
