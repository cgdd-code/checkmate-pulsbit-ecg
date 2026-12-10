"""Startpunkt für das macOS-App-Bundle (PyInstaller braucht ein Skript statt eines Entry-Points)."""

import sys

from checkmate_pulsbit_ecg.gui.app import main

if __name__ == "__main__":
    sys.exit(main())
