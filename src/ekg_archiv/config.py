"""Gemeinsame Pfade und Einstellungen für Kommandozeile und Oberfläche."""

from __future__ import annotations

import os
from pathlib import Path

from . import APP_ID


def default_data_dir() -> Path:
    env = os.environ.get("EKG_ARCHIV_DATA")
    if env:
        return Path(env)
    from platformdirs import user_data_dir

    return Path(user_data_dir(APP_ID, appauthor=False))
