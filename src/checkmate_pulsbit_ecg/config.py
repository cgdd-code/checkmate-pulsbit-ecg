"""Gemeinsame Pfade und Einstellungen für Kommandozeile und Oberfläche."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from . import APP_ID, LEGACY_APP_ID

DATA_ENV = "CHECKMATE_PULSBIT_ECG_DATA"
LEGACY_DATA_ENV = "EKG_ARCHIV_DATA"


def use_headless_qt_if_needed() -> None:
    """Ohne Bildschirm (Linux ohne X11/Wayland) die Qt-Plattform „offscreen“ wählen.

    Nicht unter Windows/macOS: Dort lädt „offscreen“ keine Systemschriften, PDFs hätten dann keinen Text.
    """
    import sys

    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def default_data_dir() -> Path:
    env = os.environ.get(DATA_ENV) or os.environ.get(LEGACY_DATA_ENV)
    if env:
        return Path(env)
    from platformdirs import user_data_dir

    return Path(user_data_dir(APP_ID, appauthor=False))


def legacy_data_dir() -> Path:
    from platformdirs import user_data_dir

    return Path(user_data_dir(LEGACY_APP_ID, appauthor=False))


def migrate_legacy_data(target: Path, old: Path | None = None) -> Path | None:
    """Übernimmt das Archiv der Vorgängerversion („ekg-archiv“, bis v0.4.0) durch Kopieren.

    Nur wenn das neue Archiv noch nicht existiert. Der alte Ordner bleibt unverändert erhalten.
    Gibt den alten Ordner zurück, wenn kopiert wurde, sonst ``None``.
    """
    old = old or legacy_data_dir()
    if old == target or (target / "archiv.sqlite").exists() or not (old / "archiv.sqlite").exists():
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(old, target, dirs_exist_ok=True)
    return old
