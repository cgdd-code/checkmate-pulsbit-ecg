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


def test_large_ecg_view_and_stepping(window):
    window.show()
    window.act_large.trigger()
    assert window.upper.isHidden()
    assert window.settings.value("large_ecg") == "true"
    window.table.selectRow(0)
    assert not window.btn_prev.isEnabled() and window.btn_next.isEnabled()
    first = window.info.text()
    window.btn_next.click()
    assert window.table.selectionModel().selectedRows()[0].row() == 1 and window.info.text() != first
    window.table.selectRow(window.model.rowCount() - 1)
    assert window.btn_prev.isEnabled() and not window.btn_next.isEnabled()
    window.act_large.trigger()
    assert not window.upper.isHidden()


def test_calendar_marks_selected_days_with_check(app):
    import datetime as dt

    from PySide6.QtCore import QDate, QRect
    from PySide6.QtGui import QImage, QPainter

    from checkmate_pulsbit_ecg.gui.views import DayCalendar

    cal = DayCalendar()
    day = dt.date(2026, 12, 3)
    cal.setCurrentPage(2026, 12)
    cal.set_recording_days({day: 2, dt.date(2026, 12, 4): 1})

    def render(d):
        img = QImage(40, 30, QImage.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        cal.paintCell(p, QRect(0, 0, 40, 30), QDate(d.year, d.month, d.day))
        p.end()
        return img

    before = render(day)
    cal._toggle(QDate(2026, 12, 3))
    assert cal.selected_days == {day}
    after = render(day)
    corner = [(x, y) for x in range(28, 39) for y in range(2, 12)]
    assert any(before.pixel(x, y) != after.pixel(x, y) for x, y in corner)  # Haken oben rechts
    assert cal._date_at(1, 0) <= dt.date(2026, 12, 1) <= cal._date_at(1, 6) or cal._date_at(2, 0) == dt.date(2026, 12, 1)


def test_about_names_third_party_engine(app):
    from checkmate_pulsbit_ecg.gui.dialogs import about_html

    html = about_html()
    assert "NeuroKit2" in html and "MIT" in html and "https://github.com/neuropsychology/NeuroKit" in html
    assert "Makowski" in html and "THIRD_PARTY_NOTICES.md" in html


def test_help_dialog_shows_guide_with_images(app):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QTextDocument

    from checkmate_pulsbit_ecg.gui.help import HelpDialog, guide_path, help_dir

    assert help_dir() is not None
    assert guide_path("de").name == "ANLEITUNG.md"
    assert guide_path("en").name == "GUIDE.md"
    assert guide_path("fr").name == "GUIDE.md"
    for lang, title in (("en", "User guide"), ("de", "Anleitung")):
        dlg = HelpDialog(None, language=lang)
        doc = dlg.browser.document()
        assert doc.toPlainText().startswith(title)
        img = doc.resource(QTextDocument.ImageResource, QUrl(f"images/{lang}/main.png"))
        assert img is not None and not img.isNull()
        dlg.close()


def test_docs_image_links_exist():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for md in (root / "README.md", root / "README.de.md", root / "docs" / "GUIDE.md", root / "docs" / "ANLEITUNG.md"):
        for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
            assert (md.parent / target).exists(), f"{md.name}: {target}"


def test_paper_scale_and_caliper(window):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    from checkmate_pulsbit_ecg.gui import paper
    from checkmate_pulsbit_ecg.gui.views import MARGIN_MM

    window.fit.setChecked(False)
    window.speed.setCurrentIndex(window.speed.findData(50.0))
    window.gain.setCurrentIndex(window.gain.findData(20.0))
    view = window.paper
    assert view.scale() == paper.Scale(50.0, 20.0, False)
    assert window.settings.value("speed_mm_s") in (50.0, "50.0", "50")
    assert "50 mm/s" in window.info.text()

    k = view.px_per_mm()
    rh = view.scale().row_height()
    y = (MARGIN_MM + rh * paper.baseline_ratio()) * k

    def mouse(kind, x_mm, y_px, buttons=Qt.LeftButton):
        pos = QPointF((MARGIN_MM + paper.LEFT_MM + x_mm) * k, y_px)
        ev = QMouseEvent(kind, pos, pos, Qt.LeftButton, buttons, Qt.NoModifier)
        {QEvent.MouseButtonPress: view.mousePressEvent, QEvent.MouseMove: view.mouseMoveEvent,
         QEvent.MouseButtonRelease: view.mouseReleaseEvent}[kind](ev)

    mouse(QEvent.MouseButtonPress, 10.0, y)  # 0,2 s
    mouse(QEvent.MouseMove, 10.0 + 40.0, y - 20 * k)  # +0,8 s bei 50 mm/s, +1 mV bei 20 mm/mV
    mouse(QEvent.MouseButtonRelease, 10.0 + 40.0, y - 20 * k, Qt.NoButton)
    dt_s, dmv = view.caliper()
    assert dt_s == pytest.approx(0.8, abs=0.004)
    assert dmv == pytest.approx(1.0, abs=0.01)
    assert "800 ms" in window.caliper_label.text() and "75/min" in window.caliper_label.text()
    view.grab()  # Zeichnen mit Messzirkel
    mouse(QEvent.MouseButtonPress, 5.0, y)
    mouse(QEvent.MouseButtonRelease, 5.0, y, Qt.NoButton)
    assert view.caliper() is None


def test_views_median_rhythm_overview(window):
    from checkmate_pulsbit_ecg.analysis import AnalysisInput
    from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine

    # ohne Analyse: Hinweis statt Diagramm
    window.table.selectRow(window.model.rowCount() - 1)
    assert window.median_note.text() == ""
    for i in range(3):
        window.views.setCurrentIndex(i)
        window.grab()
    uid = window.model.rows[-1]["record_uuid"]
    window.archive.save_analysis(uid, BasicEngine().analyze(AnalysisInput.from_ecg(window.archive.ecg(uid))))
    window.show_current()
    assert "%" not in window.median_note.text() and "Checkmate Basic" in window.median_note.text()
    for i in range(3):
        window.views.setCurrentIndex(i)
        window.grab()
    # Übersichtszeile: Sprung ans Ende der 5-min-Aufnahme scrollt das Papier
    window.views.setCurrentIndex(0)
    window.fit.setChecked(True)
    window.resize(1200, 900)
    window.show()
    window.overview.jump.emit(290.0)
    assert window.scroll.verticalScrollBar().value() > 0
    t0, t1 = window.overview._window
    assert t1 > t0 and t1 >= 250


def test_note_dialog_list_and_report(window, tmp_path, monkeypatch):
    from checkmate_pulsbit_ecg.gui import dialogs
    from checkmate_pulsbit_ecg.gui.report import create_report

    window.table.selectRow(0)
    uid = window.model.rows[0]["record_uuid"]

    def fake_exec(self):
        self.boxes["palpitations"].setChecked(True)
        self.text.setPlainText("beim Treppensteigen")
        return True

    monkeypatch.setattr(dialogs.NoteDialog, "exec", fake_exec)
    window.edit_note()
    assert window.archive.note(uid).tags == ("palpitations",)
    col = window.model.COLUMNS.index("note")
    i = next(i for i, r in enumerate(window.model.rows) if r["record_uuid"] == uid)
    assert "beim Treppensteigen" in window.model.data(window.model.index(i, col))
    from PySide6.QtPdf import QPdfDocument

    pdf = create_report(window.archive, [uid], tmp_path / "n.pdf", "detailed")
    d = QPdfDocument()
    d.load(str(pdf))
    assert "Treppensteigen" in d.getAllText(0).text()


def test_only_filter_and_hr_range(window):
    from checkmate_pulsbit_ecg.analysis.base import AnalysisResult, Hint, Quality

    rows = window.model.rows
    a, b = rows[0]["record_uuid"], rows[1]["record_uuid"]
    window.archive.save_analysis(a, AnalysisResult("x", "X", "1", {}, Quality(True),
                                                   hints=[Hint("irregular_rhythm_af_suspected")]))
    window.archive.save_analysis(b, AnalysisResult("x", "X", "1", {}, Quality(True),
                                                   hints=[Hint("no_rhythm_abnormality_detected")]))
    window.archive.set_note(b, "", ["dizziness"])
    n_all = window.model.rowCount()

    def only(key):
        window.only.setCurrentIndex(window.only.findData(key))
        return {r["record_uuid"] for r in window.model.rows}

    assert only("irregular_rhythm_af_suspected") == {a}
    assert only("any_hint") == {a}
    assert only("note") == {b}
    assert only("tag:dizziness") == {b}
    assert only("tag:chest_pain") == set()
    assert sum(window.calendar._days.values()) == 0
    assert len(only("all")) == n_all
    hrs = sorted(r["hr"] for r in window.model.rows)
    window.hr_min.setValue(hrs[-1])
    window.hr_max.setValue(250)
    window.use_hr.setChecked(True)
    assert all(r["hr"] >= hrs[-1] for r in window.model.rows) and window.model.rowCount() >= 1


def test_trend_and_compare(window, tmp_path):
    from PySide6.QtCore import QPointF

    from checkmate_pulsbit_ecg.analysis import AnalysisInput
    from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine

    for r in window.model.rows[:2]:
        uid = r["record_uuid"]
        window.archive.save_analysis(uid, BasicEngine().analyze(AnalysisInput.from_ecg(window.archive.ecg(uid))))
    dlg = window.show_trend()
    assert len(dlg.data.uuids) == window.model.rowCount()
    assert "recordings" in dlg.summary.text()
    dlg.resize(1000, 700)
    dlg.canvas.grab()
    assert dlg._hits
    idx, pt = dlg._hits[0]
    got = []
    dlg.record_clicked.connect(got.append)
    dlg._clicked(QPointF(pt.x() + 0.5, pt.y()))
    assert got == [dlg.data.uuids[idx]]
    assert window.selected_uuids() == [dlg.data.uuids[idx]]
    assert window.show_trend() is dlg  # nur ein Fenster

    window.table.selectAll()
    cmp = window.compare()
    assert len(cmp.views) == 2 and len(cmp.medians) == 2
    cmp.resize(1100, 800)
    cmp.grab()
    cmp.close()


def test_details_collapse(window, tmp_path):
    from checkmate_pulsbit_ecg.gui.main_window import MainWindow

    window.show()
    window.table.selectRow(0)
    assert window.btn_details.isChecked() and window.info.isVisible() and not window.summary.isVisible()
    window.btn_details.setChecked(False)  # einklappen
    assert not window.info.isVisible() and not window.analysis_info.isVisible() and window.summary.isVisible()
    text = window.summary.text()
    assert window.model.data(window.model.index(0, 0)) in text and "HR" in text
    w2 = MainWindow(window.archive, window.settings)  # Zustand bleibt erhalten
    assert not w2.btn_details.isChecked()
    w2.close()


def test_calendar_collapse(window):
    from PySide6.QtCore import QDate

    from checkmate_pulsbit_ecg.gui.main_window import MainWindow

    window.show()
    assert window.btn_calendar.isChecked() and window.calendar.isVisible()
    day = sorted(window.archive.recording_days())[0]
    window.calendar._toggle(QDate(day.year, day.month, day.day))
    window.btn_calendar.setChecked(False)  # einklappen: Auswahl bleibt wirksam
    assert not window.calendar.isVisible()
    assert "1" in window.btn_calendar.text() and window.calendar.selected_days
    w2 = MainWindow(window.archive, window.settings)
    assert not w2.btn_calendar.isChecked()
    w2.close()
