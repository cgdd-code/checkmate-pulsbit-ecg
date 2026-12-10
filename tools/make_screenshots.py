"""Erzeugt die Screenshots für README und Hilfe (docs/images/<sprache>/*.png) – nur mit künstlichen Daten.

Legt ein Demo-Archiv in einem Temp-Ordner an (synthetische Aufnahmen, erfundene Personen, Serien-Nr. DEMO0001),
rechnet die Analyse-Engines und fotografiert Hauptfenster, große EKG-Ansicht mit Messzirkel, Mittelwertschlag,
Rhythmus, Verlauf, Vergleich, Analyse-Dialog und eine Berichtsseite.
Die Einstellungen des Nutzers bleiben unberührt (eigene INI-Datei im Temp-Ordner).

    uv run python tools/make_screenshots.py            # en und de
    uv run python tools/make_screenshots.py --lang de
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")  # scharfe Bilder (Retina-Auflösung)

import numpy as np  # noqa: E402

from tests.synth import device_file, dlc_record, ecg_mv  # noqa: E402

OUT = ROOT / "docs" / "images"
WIDTH = 1400  # logische Fensterbreite
IMG_W = 1400  # gespeicherte Bildbreite in Pixeln

# (Zeitpunkt, Benutzerplatz 1=A/2=B, Messart, Dauer s, Rhythmus, Geräte-HR, Befundbits)
RECORDS = [
    ("20261118073000", 1, 1, 30, "regular", 66, 0x000),
    ("20261120211500", 2, 1, 30, "regular", 72, 0x000),
    ("20261122080500", 1, 2, 30, "pvc", 74, 0x00C),
    ("20261124193000", 2, 1, 60, "regular", 63, 0x000),
    ("20261126074500", 1, 1, 30, "slow", 47, 0x002),
    ("20261128200000", 2, 3, 300, "regular", 68, 0x000),
    ("20261201080000", 1, 1, 30, "af", 96, 0x024),
    ("20261202210000", 2, 1, 30, "regular", 70, 0x000),
    ("20261203073000", 1, 1, 30, "af", 104, 0x025),
    ("20261205081500", 1, 2, 30, "regular", 61, 0x000),
    ("20261207200000", 2, 1, 30, "pvc", 77, 0x008),
    ("20261209074000", 1, 1, 30, "regular", 64, 0x000),
]


def _rr(kind: str, hr: int, n: int, rng) -> np.ndarray:
    base = 60 / hr
    if kind == "af":
        return rng.uniform(0.42, 1.05, n) * base / 0.7
    rr = base + 0.02 * np.sin(np.arange(n) / 4) + rng.normal(0, 0.012, n)  # leichte Sinusarrhythmie
    if kind == "pvc":
        for i in range(6, n - 1, 11):
            rr[i], rr[i + 1] = base * 0.62, base * 1.38
    return rr


def _signal(kind: str, hr: int, seconds: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = seconds * 250 + 1
    rr = _rr(kind, hr, int(seconds * hr / 60 * 1.6) + 10, rng)
    mv, _ = ecg_mv(rr, seed=seed, noise_mv=0.012, start_s=0.35, tail_s=1.0, p_wave=kind != "af")
    if kind == "af":  # Flimmerwellen statt P-Wellen
        t = np.arange(len(mv)) / 250
        mv += 0.035 * np.sin(2 * np.pi * 6.3 * t) * (1 + 0.4 * np.sin(2 * np.pi * 0.7 * t))
    return mv[:n] * 1.1


def build_archive(directory: Path):
    from checkmate_pulsbit_ecg.analysis import AnalysisInput, registry
    from checkmate_pulsbit_ecg.archive import Archive

    a = Archive(directory, make_backup=False)
    dlc, files = b"", {}
    for i, (ts, slot, mode, sec, kind, hr, bits) in enumerate(RECORDS):
        dlc += dlc_record(ts, hr=hr, user=slot, short_result=0 if bits == 0 else 1)
        files[ts] = device_file(_signal(kind, hr, sec, seed=100 + i), hr, result=bits, mode=mode,
                                qrs=88 + i % 5 * 2, qt=372 + i % 4 * 6, qtc=398 + i % 3 * 7, pvcs=3 if kind == "pvc" else 0)
    a.import_files("DEMO0001", dlc, files, transport="demo")
    for p in a.persons():
        if p.default_label == "A":
            a.rename_person(p.person_id, "Erika Muster")
        elif p.default_label == "B":
            a.rename_person(p.person_id, "Max Muster")
    by_name = {r["record_name"]: r["record_uuid"] for r in a.recordings()}
    for name, tags in (("20261126074500", ["dizziness"]), ("20261201080000", ["palpitations"]),
                       ("20261203073000", ["palpitations", "after_exercise"])):
        a.set_note(by_name[name], "", tags)  # nur Schlagworte: erscheinen übersetzt
    engines = registry.available_engines()
    for r in a.recordings():
        inp = AnalysisInput.from_ecg(a.ecg(r["record_uuid"]))
        for e in engines:
            a.save_analysis(r["record_uuid"], e.analyze(inp))
    return a


def _save(pix_or_img, path: Path) -> None:
    from PySide6.QtCore import Qt

    img = pix_or_img.toImage() if hasattr(pix_or_img, "toImage") else pix_or_img
    img = img.scaledToWidth(IMG_W, Qt.SmoothTransformation)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), "PNG")
    print(f"{path.relative_to(ROOT)}  {img.width()}×{img.height()}  {path.stat().st_size // 1024} KB")


def shoot(app, archive, lang: str, tmp: Path) -> None:
    from PySide6.QtCore import QDate, QSettings, QSize, Qt
    from PySide6.QtPdf import QPdfDocument

    from checkmate_pulsbit_ecg.gui.app import install_translators
    from checkmate_pulsbit_ecg.gui.dialogs import AnalysisDialog
    from checkmate_pulsbit_ecg.gui.main_window import MainWindow
    from checkmate_pulsbit_ecg.gui.report import create_report

    for t in getattr(app, "_shot_translators", []):
        app.removeTranslator(t)
    app._shot_translators = install_translators(app, lang)
    settings = QSettings(str(tmp / f"settings-{lang}.ini"), QSettings.IniFormat)
    settings.setValue("show_beats", "true")
    settings.setValue("large_ecg", "false")
    w = MainWindow(archive, settings)
    w.resize(WIDTH, 900)
    w.show()
    w.calendar.setCurrentPage(2026, 12)
    af = next(i for i, r in enumerate(w.model.rows) if r["record_name"] == "20261203073000")
    w.table.selectRow(af)
    w.table.scrollToBottom()
    app.processEvents()
    _save(w.grab(), OUT / lang / "main.png")

    # Kalender mit zwei gewählten Tagen (Haken) als eigenes kleines Bild
    for d in (1, 3):
        w.calendar._toggle(QDate(2026, 12, d))
    app.processEvents()
    box = w.calendar.parentWidget()
    path = OUT / lang / "calendar.png"
    img = box.grab().toImage()  # kleine Bilder in logischer Größe (nicht doppelt so groß wie im Programm)
    img.scaledToWidth(int(img.width() / img.devicePixelRatio()), Qt.SmoothTransformation).save(str(path), "PNG")
    print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")
    w.calendar.clear_days()
    pvc = next(i for i, r in enumerate(w.model.rows) if r["record_name"] == "20261207200000")
    w.table.selectRow(pvc)
    w.act_large.trigger()
    app.processEvents()
    # Messzirkel zwischen zwei R-Zacken (Zeit) und bis 1 mV über der Grundlinie (Spannung)
    beats = w._ordered(archive.latest_analyses(w.model.rows[pvc]["record_uuid"]))[0].beats
    from PySide6.QtCore import QPointF

    from checkmate_pulsbit_ecg.gui import paper as paper_mod

    sc = w.paper.scale()
    base = sc.row_height() * paper_mod.baseline_ratio()
    x0, x1 = (paper_mod.LEFT_MM + beats[k] / 250 * sc.speed_mm_s for k in (1, 2))
    w.paper._cal = (QPointF(x0, base), QPointF(x1, base - sc.gain_mm_mv))
    w.paper.caliper_changed.emit(w.paper.caliper())
    app.processEvents()
    _save(w.grab(), OUT / lang / "large.png")
    w.paper.clear_caliper()
    w.views.setCurrentIndex(1)
    app.processEvents()
    _save(w.grab(), OUT / lang / "median.png")
    w.table.selectRow(af)
    w.views.setCurrentIndex(2)
    app.processEvents()
    _save(w.grab(), OUT / lang / "rhythm.png")
    w.views.setCurrentIndex(0)
    w.act_large.trigger()

    # Verlauf einer Person
    w.person.setCurrentIndex(w.person.findText("Erika Muster"))
    app.processEvents()
    trend = w.show_trend()
    trend.resize(1100, 760)
    app.processEvents()
    _save(trend.grab(), OUT / lang / "trend.png")
    trend.close()
    w.person.setCurrentIndex(0)
    app.processEvents()

    # Vergleich zweier Aufnahmen
    from PySide6.QtCore import QItemSelectionModel

    sm = w.table.selectionModel()
    sm.clearSelection()
    for name in ("20261201080000", "20261209074000"):
        i = next(i for i, r in enumerate(w.model.rows) if r["record_name"] == name)
        sm.select(w.model.index(i, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)
    cmp = w.compare()
    cmp.resize(1250, 860)
    app.processEvents()
    _save(cmp.grab(), OUT / lang / "compare.png")
    cmp.close()

    dlg = AnalysisDialog(w, 1, len(w.model.rows), len(w.model.rows))
    dlg.show()
    app.processEvents()
    pix = dlg.grab()
    img = pix.toImage()
    path = OUT / lang / "analysis.png"
    img.scaledToWidth(int(img.width() / img.devicePixelRatio()), Qt.SmoothTransformation).save(str(path), "PNG")
    print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")
    dlg.close()

    uuid = w.model.rows[af]["record_uuid"]
    pdf = create_report(archive, [uuid], tmp / f"report-{lang}.pdf", "detailed")
    doc = QPdfDocument()
    doc.load(str(pdf))
    _save(doc.render(0, QSize(IMG_W, int(IMG_W * 210 / 297))), OUT / lang / "report.png")
    w.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", nargs="*", default=["en", "de"])
    args = ap.parse_args()
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        archive = build_archive(tmp / "archive")
        try:
            for lang in args.lang:
                shoot(app, archive, lang, tmp)
        finally:
            archive.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
