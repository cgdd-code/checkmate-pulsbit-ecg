"""Startpunkt für die gebauten Programme (PyInstaller braucht ein Skript statt eines Entry-Points)."""

import hashlib
import os
import sys


def _persistent_matplotlib_cache() -> None:
    """NeuroKit2 importiert matplotlib. PyInstallers Laufzeit-Hook legt dessen Konfiguration bei jedem Start in einen
    neuen Temp-Ordner, matplotlib baut dann jedes Mal den Schriften-Cache neu (macOS: ~20 s). Hier ein fester Ordner je
    Programmversion und Installationsort."""
    try:
        from platformdirs import user_cache_dir

        from checkmate_pulsbit_ecg import APP_ID, __version__

        tag = hashlib.sha256(sys.executable.encode("utf-8")).hexdigest()[:8]
        path = os.path.join(user_cache_dir(APP_ID, appauthor=False), f"matplotlib-{__version__}-{tag}")
        os.makedirs(path, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = path
    except Exception:  # noqa: BLE001 – dann eben der Temp-Ordner
        pass


if getattr(sys, "frozen", False):
    _persistent_matplotlib_cache()

from checkmate_pulsbit_ecg.gui.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
