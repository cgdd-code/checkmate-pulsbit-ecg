"""Selbsttest für gebaute Programme (PyInstaller): sind alle zur Laufzeit nachgeladenen Bausteine enthalten?

Aufruf: ``<Programm> --selftest [Berichtsdatei]``. Fensterprogramme haben unter Windows keine Konsole (``sys.stdout``
ist ``None``), deshalb kann der Bericht in eine Datei gehen. Rückgabewert 0 = alles da, 1 = etwas fehlt.
"""

from __future__ import annotations

import importlib
import sys
import traceback
from pathlib import Path


def _bleak_backend() -> str:
    if sys.platform == "darwin":
        return "bleak.backends.corebluetooth.scanner"
    if sys.platform == "win32":
        return "bleak.backends.winrt.scanner"
    return "bleak.backends.bluezdbus.scanner"


def checks() -> list[tuple[str, bool, str]]:
    """Liste (Prüfung, ok, Detail)."""
    out: list[tuple[str, bool, str]] = []

    def try_import(name: str) -> None:
        try:
            importlib.import_module(name)
            out.append((f"import {name}", True, ""))
        except Exception as e:  # noqa: BLE001
            out.append((f"import {name}", False, f"{type(e).__name__}: {e}"))

    for mod in ("hid", "bleak", _bleak_backend(), "numpy", "scipy.signal", "PySide6.QtWidgets", "PySide6.QtGui",
                "checkmate_pulsbit_ecg.gui.main_window", "checkmate_pulsbit_ecg.gui.report",
                "checkmate_pulsbit_ecg.export.exporter"):
        try_import(mod)

    try:
        from .gui.app import I18N_DIR

        qm = sorted(p.name for p in Path(I18N_DIR).glob("*.qm"))
        out.append(("translations", bool(qm), ", ".join(qm) or f"keine .qm in {I18N_DIR}"))
    except Exception as e:  # noqa: BLE001
        out.append(("translations", False, f"{type(e).__name__}: {e}"))

    try:
        from .gui.help import guide_path, help_dir

        d = help_dir()
        guides = [guide_path(lang) for lang in ("en", "de")]
        ok = d is not None and all(g is not None for g in guides) and any((d / "images").glob("*/*.png"))
        out.append(("help", ok, ", ".join(g.name for g in guides if g) if ok else f"Anleitung fehlt ({d})"))
    except Exception as e:  # noqa: BLE001
        out.append(("help", False, f"{type(e).__name__}: {e}"))

    try:
        from .analysis import registry
    except ImportError:
        registry = None  # Analyse-Paket (noch) nicht vorhanden
    if registry is not None:
        import numpy as np

        from .analysis import AnalysisInput

        # Kurzes künstliches EKG (70/min); rechnet jede Engine einmal, damit auch lazy Importe geprüft sind
        fs, n = 250.0, 2500
        t = np.arange(n) / fs
        mv = sum(np.exp(-((t - c) ** 2) / (2 * 0.01**2)) for c in np.arange(0.4, 10, 60 / 70))
        mv = mv + 0.3 * sum(np.exp(-((t - c - 0.28) ** 2) / (2 * 0.045**2)) for c in np.arange(0.4, 10, 60 / 70))
        for eng in registry.engines():
            ok, reason = eng.available()
            if ok:
                try:
                    res = eng.analyze(AnalysisInput(mv, fs))
                    ok = len(res.beats) >= 10
                    reason = f"{len(res.beats)} beats"
                    if eng.key == "neurokit2":  # Wellenabgrenzung braucht weitere, lazy geladene Module
                        ok = ok and bool(res.waves)
                        reason += f", {len(res.waves)} wave types"
                except Exception as e:  # noqa: BLE001
                    ok, reason = False, f"{type(e).__name__}: {e}"
            out.append((f"engine {eng.key} {eng.version}", ok, reason))
    return out


def run(report: str | None = None) -> int:
    from . import APP_NAME, __version__

    try:
        results = checks()
        lines = [f"{APP_NAME} {__version__} selftest ({sys.platform})"]
        lines += [f"{'OK  ' if ok else 'FAIL'} {name}{(' – ' + detail) if detail else ''}" for name, ok, detail in results]
        code = 0 if all(ok for _, ok, _ in results) else 1
    except Exception:  # noqa: BLE001
        lines, code = [traceback.format_exc()], 1
    lines.append("RESULT: " + ("OK" if code == 0 else "FAIL"))
    text = "\n".join(lines) + "\n"
    if report:
        Path(report).write_text(text, encoding="utf-8")
    if sys.stdout is not None:
        sys.stdout.write(text)
    return code
