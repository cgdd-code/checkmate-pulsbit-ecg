"""Rauchtest der Oberfläche (unter Linux ohne Bildschirm mit QT_QPA_PLATFORM=offscreen)."""

import asyncio

import pytest

from checkmate_pulsbit_ecg.config import use_headless_qt_if_needed  # noqa: E402

use_headless_qt_if_needed()
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QSettings  # noqa: E402

from checkmate_pulsbit_ecg.archive import Archive  # noqa: E402
from checkmate_pulsbit_ecg.device.session import download  # noqa: E402

from .synth import dlc_record, ecg_file  # noqa: E402
from .test_archive import _device  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def window(app, tmp_path):
    from checkmate_pulsbit_ecg.gui.main_window import MainWindow

    a = Archive(tmp_path / "data")
    a.import_download(asyncio.run(download(_device())))
    a.import_files("SN-5MIN", dlc_record("20261210090000"), {"20261210090000": ecg_file(seconds=300, mode=3, extra=1)})
    w = MainWindow(a, QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    yield w
    w.close()
    a.close()


def test_list_selection_and_paper(window):
    assert window.model.rowCount() == 5
    window.table.selectRow(4)
    assert window.paper.height() > window.paper.width()  # 5 min = 30 Zeilen
    assert "300.0 s" in window.info.text()


def test_person_filter_and_calendar(window):
    import datetime as dt

    window.person.setCurrentIndex(window.person.findData(-2))  # nicht zugeordnet
    assert window.model.rowCount() == 3
    window.person.setCurrentIndex(0)
    window.calendar._toggle(__import__("PySide6.QtCore").QtCore.QDate(2026, 12, 3))
    assert window.calendar.selected_days == {dt.date(2026, 12, 3)} and window.model.rowCount() == 2


def test_filter_profile_switch(window):
    window.table.selectRow(0)
    window.filters.set_profile("monitor")
    assert window.filters.spec().notch_hz == 50
    window.filters.median.setChecked(True)
    assert window.filters.profile_key() == "custom"


def test_german_translation_complete(app):
    from checkmate_pulsbit_ecg.gui.app import I18N_DIR

    ts = (I18N_DIR / "checkmate_pulsbit_ecg_de.ts").read_text(encoding="utf-8")
    assert 'type="unfinished"' not in ts
    assert (I18N_DIR / "checkmate_pulsbit_ecg_de.qm").exists()


def test_fit_to_width(window):
    window.resize(1400, 900)
    window.show()
    window.fit.setChecked(True)
    window._apply_fit()
    window.table.selectRow(0)
    assert abs(window.paper.width() - window.scroll.viewport().width()) <= 2
    window.fit.setChecked(False)
    assert window.zoom.isEnabled()


def test_analysis_run_store_and_show(window):
    from PySide6.QtCore import QTimer

    from checkmate_pulsbit_ecg.gui.dialogs import AnalysisRunDialog

    window.table.selectRow(0)
    assert "not analysed yet" in window.analysis_info.text()
    uuids = [r["record_uuid"] for r in window.model.rows]
    dlg = AnalysisRunDialog(window, window.archive, uuids, ["checkmate-basic"])
    QTimer.singleShot(20000, dlg.reject)  # Sicherung gegen Hängen
    dlg.exec()
    assert dlg.saved == len(uuids) and not dlg.errors
    assert set(window.archive.analyzed_engines()) == set(uuids)
    window.show_current()
    text = window.analysis_info.text()
    assert "Checkmate Basic" in text and "hint, not a diagnosis" in text
    assert window.paper._beats is not None and len(window.paper._beats) > 10
    window.show_beats.setChecked(False)
    assert window.paper._beats is None
