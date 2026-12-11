"""Hauptfenster: Auswahl (Person, Kalender, Zeitraum), Aufnahmeliste, EKG-Papier mit Filtern, Aktionen."""

from __future__ import annotations

import datetime as dt
import html

from PySide6.QtCore import QDate, QEvent, QItemSelectionModel, QLocale, QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QSizePolicy,
    QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox, QPushButton, QScrollArea, QSlider, QSpinBox, QSplitter,
    QTabWidget, QTableView, QToolButton, QVBoxLayout, QWidget,
)

from .. import APP_NAME
from ..archive import Archive
from ..device import formats
from ..dsp.filters import apply
from ..export import export_recordings
from . import paper, plots, texts
from .help import show_help
from .dialogs import (
    AnalysisDialog, AnalysisRunDialog, ExportDialog, NoteDialog, PersonsDialog, ReadDialog, ReportDialog,
    SettingsDialog,
    auto_analyze, show_about,
)
from .models import RecordingModel
from .views import MARGIN_MM, DayCalendar, EcgPaperView, FilterBar, MmCanvas, OverviewStrip

ALL, UNASSIGNED = -1, -2


class MainWindow(QMainWindow):
    def __init__(self, archive: Archive, settings: QSettings):
        super().__init__()
        self.archive = archive
        self.settings = settings
        self.setWindowTitle(f"{APP_NAME} – {texts.disclaimer()}")
        self.resize(1400, 900)
        self._build_actions()
        self._build_ui()
        self.refresh()

    # ------------------------------------------------------------------ Aufbau

    def _build_actions(self) -> None:
        tb = self.addToolBar(self.tr("Main"))
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)

        def act(text, fn, shortcut=None):
            a = QAction(text, self)
            a.triggered.connect(fn)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            tb.addAction(a)
            return a

        self.act_usb = act(self.tr("Read via USB"), lambda: self.read_device("usb"))
        self.act_ble = act(self.tr("Read via Bluetooth"), lambda: self.read_device("ble"))
        tb.addSeparator()
        self.act_report = act(self.tr("Report (PDF) …"), self.report, "Ctrl+P")
        self.act_export = act(self.tr("Export …"), self.export, "Ctrl+E")
        self.act_analyze = act(self.tr("Analyse …"), self.analyze)
        self.act_trend = act(self.tr("Trend …"), self.show_trend, "Ctrl+T")
        self.act_trend.setToolTip(self.tr("Measurements of the recordings in the list over time (Ctrl+T)"))
        tb.addSeparator()
        self.act_large = act(self.tr("Large ECG view"), self._set_large_ecg, "Ctrl+L")
        self.act_large.setCheckable(True)
        self.act_large.setToolTip(self.tr("Hide selection, calendar and list to enlarge the ECG (Ctrl+L)"))
        act(self.tr("Persons …"), self.edit_persons)
        tb.addSeparator()
        act(self.tr("Settings …"), self.edit_settings)
        self.act_help = act(self.tr("Help"), lambda: show_help(self), "F1")
        self.act_help.setShortcuts([QKeySequence("F1"), QKeySequence(QKeySequence.HelpContents)])
        self.act_help.setToolTip(self.tr("User guide (F1)"))
        act(self.tr("About"), lambda: show_about(self))

    def _build_ui(self) -> None:
        # Auswahl links
        left = QWidget()
        ll = QVBoxLayout(left)
        sel = QGroupBox(self.tr("Selection"))
        form = QFormLayout(sel)
        self.person = QComboBox()
        self.person.currentIndexChanged.connect(self.refresh_list)
        form.addRow(self.tr("Person:"), self.person)
        self.use_range = QCheckBox(self.tr("Period"))
        self.date_from = QDateEdit(calendarPopup=True)
        self.date_to = QDateEdit(calendarPopup=True)
        for w in (self.date_from, self.date_to):
            w.setDisplayFormat("yyyy-MM-dd")
            w.setDate(QDate.currentDate())
            w.dateChanged.connect(self.refresh_list)
        self.use_range.toggled.connect(self.refresh_list)
        rng = QWidget()
        rl = QHBoxLayout(rng)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self.date_from)
        rl.addWidget(QLabel("–"))
        rl.addWidget(self.date_to)
        form.addRow(self.use_range, rng)
        # Nur Aufnahmen mit bestimmten Auffälligkeiten, Notizen oder Herzfrequenz (Geräte-HF)
        from ..archive.store import NOTE_TAGS

        self.only = QComboBox()
        for key, label in (
            ("all", self.tr("all recordings")),
            ("device_abnormal", self.tr("device finding not regular")),
            ("any_hint", self.tr("any analysis hint")),
            ("irregular_rhythm_af_suspected", self.tr("hint: irregular rhythm / atrial fibrillation")),
            ("premature_beats", self.tr("hint: premature beats")),
            ("bradycardia", self.tr("hint: slow heart rate")),
            ("tachycardia", self.tr("hint: fast heart rate")),
            ("note", self.tr("with note or symptom")),
        ):
            self.only.addItem(label, key)
        for tag in NOTE_TAGS:
            self.only.addItem(self.tr("symptom: %1").replace("%1", texts.note_tag_text(tag)), "tag:" + tag)
        self.only.currentIndexChanged.connect(self.refresh_list)
        form.addRow(self.tr("Only:"), self.only)
        self.use_hr = QCheckBox(self.tr("HR"))
        self.use_hr.setToolTip(self.tr("Heart rate measured by the device, per minute"))
        self.hr_min, self.hr_max = QSpinBox(), QSpinBox()
        for w, v in ((self.hr_min, 40), (self.hr_max, 100)):
            w.setRange(20, 250)
            w.setValue(v)
            w.setSuffix(" /min")
            w.valueChanged.connect(self.refresh_list)
        self.use_hr.toggled.connect(self.refresh_list)
        hr_box = QWidget()
        hl = QHBoxLayout(hr_box)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.hr_min)
        hl.addWidget(QLabel("–"))
        hl.addWidget(self.hr_max)
        form.addRow(self.use_hr, hr_box)
        ll.addWidget(sel)
        # Kalender, einklappbar: eingeklappt nur „Kalenderauswahl: X Tage angewählt“
        cal_box = QGroupBox()
        outer = QVBoxLayout(cal_box)
        self.btn_calendar = QToolButton()
        self.btn_calendar.setCheckable(True)
        self.btn_calendar.setAutoRaise(True)
        self.btn_calendar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_calendar.setToolTip(self.tr("Show or hide the calendar"))
        self.btn_calendar.setChecked(self.settings.value("calendar_collapsed", "false") not in (True, "true"))
        outer.addWidget(self.btn_calendar)
        self.calendar_body = QWidget()
        cl = QVBoxLayout(self.calendar_body)
        cl.setContentsMargins(0, 0, 0, 0)
        self.calendar = DayCalendar()
        self.calendar.days_changed.connect(self.refresh_list)
        cl.addWidget(self.calendar)
        self.days_label = QLabel()
        self.days_label.setWordWrap(True)
        cl.addWidget(self.days_label)
        clear = QPushButton(self.tr("Clear day selection"))
        clear.clicked.connect(self.calendar.clear_days)
        cl.addWidget(clear)
        outer.addWidget(self.calendar_body)
        self.btn_calendar.toggled.connect(self._set_calendar_visible)
        self._set_calendar_visible(self.btn_calendar.isChecked())
        ll.addWidget(cal_box)
        ll.addStretch(1)
        ll.setContentsMargins(0, 0, 0, 0)

        # Liste
        self.model = RecordingModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.selectionModel().selectionChanged.connect(self.show_current)
        self.count_label = QLabel()

        # EKG-Ansicht
        self.filters = FilterBar()
        self.filters.changed.connect(self.show_current)
        self.zoom = QSlider(Qt.Horizontal)
        self.zoom.setRange(50, 300)
        self.zoom.setValue(100)
        self.zoom.setMaximumWidth(160)
        self.zoom.valueChanged.connect(lambda v: self.paper.set_zoom(v / 100))
        self.fit = QCheckBox(self.tr("Fit to window width"))
        self.fit.setChecked(self.settings.value("fit_width", "true") in (True, "true"))
        self.fit.toggled.connect(self._apply_fit)
        self.show_beats = QCheckBox(self.tr("Mark R peaks"))
        self.show_beats.setToolTip(self.tr("Beats found by the automatic analysis (hint, not a diagnosis)"))
        self.show_beats.setChecked(self.settings.value("show_beats", "true") in (True, "true"))
        self.show_beats.toggled.connect(self._toggle_beats)
        self.btn_prev = QToolButton()
        self.btn_prev.setText("◀")
        self.btn_prev.setToolTip(self.tr("Previous recording (Alt+Left)"))
        self.btn_prev.setShortcut(QKeySequence("Alt+Left"))
        self.btn_prev.clicked.connect(lambda: self.step_recording(-1))
        self.btn_next = QToolButton()
        self.btn_next.setText("▶")
        self.btn_next.setToolTip(self.tr("Next recording (Alt+Right)"))
        self.btn_next.setShortcut(QKeySequence("Alt+Right"))
        self.btn_next.clicked.connect(lambda: self.step_recording(1))
        # Darstellung: Vorschub, Verstärkung, Umdrehen (nur Anzeige und Bericht, Daten bleiben unverändert)
        self.speed = QComboBox()
        for v in paper.SPEEDS:
            self.speed.addItem(f"{v:g} mm/s", v)
        self.gain = QComboBox()
        for v in paper.GAINS:
            self.gain.addItem(f"{v:g} mm/mV", v)
        self.speed.setCurrentIndex(max(0, self.speed.findData(float(self.settings.value("speed_mm_s", 25.0)))))
        self.gain.setCurrentIndex(max(0, self.gain.findData(float(self.settings.value("gain_mm_mv", 10.0)))))
        self.invert = QCheckBox(self.tr("Invert"))
        self.invert.setToolTip(self.tr("Show the curve upside down, e.g. if the electrodes were swapped"))
        self.invert.setChecked(self.settings.value("invert", "false") in (True, "true"))
        self.caliper_label = QLabel(self.tr("Caliper: drag on the ECG"))
        self.caliper_label.setToolTip(self.tr("Drag on the ECG to measure time (ms, /min) and voltage (mV); "
                                              "click or Esc removes the caliper"))
        self.paper = EcgPaperView()
        self.paper.set_scale(self.scale())
        self.paper.caliper_changed.connect(self._show_caliper)
        for w in (self.speed, self.gain):
            w.currentIndexChanged.connect(self._apply_scale)
        self.invert.toggled.connect(self._apply_scale)
        scroll = QScrollArea()
        scroll.setWidget(self.paper)
        scroll.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.scroll = scroll
        scroll.viewport().installEventFilter(self)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.analysis_info = QLabel()
        self.analysis_info.setWordWrap(True)
        self.analysis_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # Einklappbare Angaben: eingeklappt bleibt eine Zeile mit Datum und den wichtigsten Werten
        self.summary = QLabel()
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.summary.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # lange Zeile wird abgeschnitten
        self.btn_details = QToolButton()
        self.btn_details.setCheckable(True)
        self.btn_details.setAutoRaise(True)
        self.btn_details.setToolTip(self.tr("Show or hide the details of the recording (Ctrl+I)"))
        self.btn_details.setShortcut(QKeySequence("Ctrl+I"))
        self.btn_details.setChecked(self.settings.value("details_collapsed", "false") not in (True, "true"))
        self.btn_details.toggled.connect(self._set_details_visible)

        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.table)
        tl.addWidget(self.count_label)
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        fl = QHBoxLayout()
        fl.addWidget(self.btn_prev)
        fl.addWidget(self.btn_next)
        fl.addWidget(self.filters, 1)
        bl.addLayout(fl)
        dl = QHBoxLayout()
        dl.addWidget(QLabel(self.tr("Paper:")))
        dl.addWidget(self.speed)
        dl.addWidget(self.gain)
        dl.addWidget(self.invert)
        dl.addSpacing(12)
        dl.addWidget(self.show_beats)
        dl.addWidget(self.fit)
        dl.addWidget(QLabel(self.tr("Zoom")))
        dl.addWidget(self.zoom)
        dl.addSpacing(12)
        dl.addWidget(self.caliper_label, 1)
        self.btn_note = QPushButton(self.tr("Note …"))
        self.btn_note.setToolTip(self.tr("Symptoms and a note for the selected recording (Ctrl+N)"))
        self.btn_note.setShortcut(QKeySequence("Ctrl+N"))
        self.btn_note.clicked.connect(self.edit_note)
        dl.addWidget(self.btn_note)
        bl.addLayout(dl)
        il = QHBoxLayout()
        il.setContentsMargins(0, 0, 0, 0)
        il.addWidget(self.btn_details, 0, Qt.AlignTop)
        iv = QVBoxLayout()
        iv.setContentsMargins(0, 0, 0, 0)
        iv.setSpacing(2)
        iv.addWidget(self.summary)
        iv.addWidget(self.info)
        iv.addWidget(self.analysis_info)
        il.addLayout(iv, 1)
        bl.addLayout(il)
        self._set_details_visible(self.btn_details.isChecked())
        # Ansichten: EKG-Papier (mit Übersichtszeile), Mittelwertschlag, Rhythmus
        self.overview = OverviewStrip()
        self.overview.jump.connect(self._jump_to)
        for bar in (scroll.verticalScrollBar(), scroll.horizontalScrollBar()):
            bar.valueChanged.connect(self._update_overview_window)
            bar.rangeChanged.connect(self._update_overview_window)
        ecg_tab = QWidget()
        el = QVBoxLayout(ecg_tab)
        el.setContentsMargins(0, 0, 0, 0)
        el.addWidget(self.overview)
        el.addWidget(scroll, 1)
        self.median_view = MmCanvas(width_mm=120, height_mm=70)
        self.rhythm_view = MmCanvas(width_mm=220, height_mm=60)
        self.median_note = QLabel()
        self.median_note.setWordWrap(True)
        self.rhythm_note = QLabel(self.tr(
            "Tachogram: heart rate of every beat over time. Poincaré plot: each RR interval against the next – a "
            "regular rhythm forms a tight cluster on the diagonal, an irregular rhythm a wide cloud, premature beats "
            "(orange) separate islands. Hint, not a diagnosis."))
        self.rhythm_note.setWordWrap(True)
        med_tab, rhy_tab = QWidget(), QWidget()
        for tab, view, note in ((med_tab, self.median_view, self.median_note),
                                (rhy_tab, self.rhythm_view, self.rhythm_note)):
            tl_ = QVBoxLayout(tab)
            tl_.addWidget(view, 1)
            tl_.addWidget(note)
        self.views = QTabWidget()
        self.views.addTab(ecg_tab, self.tr("ECG"))
        self.views.addTab(med_tab, self.tr("Median beat"))
        self.views.addTab(rhy_tab, self.tr("Rhythm"))
        self.views.setCurrentIndex(int(self.settings.value("view_tab", 0)))
        self.views.currentChanged.connect(lambda i: self.settings.setValue("view_tab", i))
        bl.addWidget(self.views, 1)
        # oben: Auswahl/Kalender links neben der Liste (gleiche Höhe); unten: EKG über die ganze Breite
        upper = self.upper = QSplitter(Qt.Horizontal)
        left_scroll = QScrollArea()  # Auswahl darf scrollen, damit das Fenster auch auf kleinen Bildschirmen passt
        left_scroll.setWidget(left)
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QScrollArea.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_scroll.setMinimumWidth(left.sizeHint().width() + 16)
        upper.addWidget(left_scroll)
        upper.addWidget(top)
        upper.setStretchFactor(0, 0)
        upper.setStretchFactor(1, 1)
        upper.setSizes([340, 1060])
        main = QSplitter(Qt.Vertical)
        main.addWidget(upper)
        main.addWidget(bottom)
        main.setStretchFactor(0, 0)
        main.setStretchFactor(1, 1)
        main.setSizes([left.sizeHint().height(), 600])
        self.setCentralWidget(main)
        if self.settings.value("large_ecg", "false") in (True, "true"):
            self.act_large.setChecked(True)
            self._set_large_ecg(True)
        self.statusBar().addPermanentWidget(QLabel(f"<b>{texts.disclaimer()}</b>"))

    def eventFilter(self, obj, event) -> bool:
        if obj is self.scroll.viewport() and event.type() == QEvent.Resize:
            self._apply_fit()
        return super().eventFilter(obj, event)

    def scale(self) -> paper.Scale:
        return paper.Scale(self.speed.currentData(), self.gain.currentData(), self.invert.isChecked())

    def _apply_scale(self) -> None:
        sc = self.scale()
        self.settings.setValue("speed_mm_s", sc.speed_mm_s)
        self.settings.setValue("gain_mm_mv", sc.gain_mm_mv)
        self.settings.setValue("invert", "true" if sc.invert else "false")
        self.paper.set_scale(sc)
        self._apply_fit()
        self.show_current()

    def _show_caliper(self, val) -> None:
        self.caliper_label.setText(self.tr("Caliper: %1").replace("%1", EcgPaperView.caliper_text(*val))
                                   if val else self.tr("Caliper: drag on the ECG"))

    def _set_plots(self, mv, fs: float, beats, waves: dict, engine: str = "") -> None:
        """Mittelwertschlag und Rhythmus-Grafiken aus den R-Zacken der ersten Engine (wie die Markierungen)."""
        from ..dsp import beats as beatmod

        if mv is None or beats is None or len(beats) < 3:
            text = self.tr("not analysed yet (toolbar: Analyse …)") if mv is not None else ""
            for v in (self.median_view, self.rhythm_view):
                v.set_painter((lambda p, r, t=text: plots.no_data(p, r, t)) if text else None)
            self.median_note.setText("")
            return
        sign = -1.0 if self.scale().invert else 1.0
        bs = beatmod.beat_matrix(sign * mv, fs, beats)
        waves_ms = beatmod.wave_offsets_ms(waves, beats, fs)
        t_s, rr = beatmod.rr_series(beats, fs)
        prem = beatmod.premature_mask(beats, fs)
        prem_rr = prem[1:] if len(prem) > 1 else prem
        n_prem = int(bs.premature.sum())
        self.median_view.set_painter(lambda p, r: plots.paint_median_beat(p, r, bs, True, waves_ms))
        self.rhythm_view.set_painter(lambda p, r: plots.paint_rhythm(p, r, t_s, rr, prem_rr, True))
        self.median_note.setText(
            self.tr("Median of %1 normal beats (black), all beats grey, premature beats orange (%2). Beats: %3. "
                    "Hint, not a diagnosis.").replace("%1", str(len(bs.beats) - n_prem)).replace("%2", str(n_prem))
            .replace("%3", engine))

    def _update_overview_window(self, *_args) -> None:
        sc = self.paper.scale()
        k = self.paper.px_per_mm()
        if not k:
            return
        rh = sc.row_height()
        y0 = self.scroll.verticalScrollBar().value() / k - MARGIN_MM
        y1 = y0 + self.scroll.viewport().height() / k
        self.overview.set_window(max(0.0, y0 / rh) * sc.row_seconds, max(0.0, y1 / rh) * sc.row_seconds)

    def _jump_to(self, t_s: float) -> None:
        x, y = self.paper.time_to_px(t_s)
        self.scroll.verticalScrollBar().setValue(int(y - self.scroll.viewport().height() * 0.3))
        self.scroll.horizontalScrollBar().setValue(int(x - self.scroll.viewport().width() / 2))

    def _apply_fit(self) -> None:
        on = self.fit.isChecked()
        self.settings.setValue("fit_width", "true" if on else "false")
        self.zoom.setEnabled(not on)
        self.paper.set_fit_width(self.scroll.viewport().width() if on else None)

    # ------------------------------------------------------------------ Daten

    def person_labels(self) -> dict[int, str]:
        return {p.person_id: p.display_name or texts.person_default(p.default_label) for p in self.archive.persons()}

    def refresh(self) -> None:
        current = self.person.currentData()
        self.person.blockSignals(True)
        self.person.clear()
        self.person.addItem(self.tr("All"), ALL)
        for pid, label in self.person_labels().items():
            self.person.addItem(label, pid)
        self.person.addItem(self.tr("(not assigned)"), UNASSIGNED)
        self.person.setCurrentIndex(max(0, self.person.findData(current)))
        self.person.blockSignals(False)
        days = self.archive.recording_days()
        self.calendar.set_recording_days(days)
        if days and not self.use_range.isChecked():
            first, last = min(days), max(days)
            for w, d in ((self.date_from, first), (self.date_to, last)):
                w.blockSignals(True)
                w.setDate(QDate(d.year, d.month, d.day))
                w.blockSignals(False)
            self.calendar.setSelectedDate(QDate(last.year, last.month, last.day))
        self.refresh_list()

    def query_kwargs(self) -> dict:
        kw: dict = {}
        pid = self.person.currentData()
        if pid == UNASSIGNED:
            kw["unassigned"] = True
        elif pid not in (None, ALL):
            kw["person_id"] = pid
        if self.use_range.isChecked():
            kw["date_from"] = self.date_from.date().toPython()
            kw["date_to"] = self.date_to.date().toPython()
        if self.calendar.selected_days:
            kw["days"] = sorted(self.calendar.selected_days)
        return kw

    def filter_rows(self, rows) -> list:
        """Filter „Nur:“ und Herzfrequenz-Bereich (nach der Datenbankabfrage)."""
        key = self.only.currentData() if hasattr(self, "only") else "all"
        use_hr = hasattr(self, "use_hr") and self.use_hr.isChecked()
        if key == "all" and not use_hr:
            return list(rows)
        hints = self.archive.hint_codes() if key not in ("all", "device_abnormal", "note") and \
            not key.startswith("tag:") else {}
        notes = self.archive.notes() if key == "note" or key.startswith("tag:") else {}
        out = []
        for r in rows:
            diag = formats.DeviceDiagnosis(r["diagnosis"])
            if use_hr and (diag.poor_signal or not self.hr_min.value() <= (r["hr"] or 0) <= self.hr_max.value()):
                continue
            codes = hints.get(r["record_uuid"], set())
            note = notes.get(r["record_uuid"])
            ok = {
                "all": True,
                "device_abnormal": not diag.regular,
                "any_hint": bool(codes - {"no_rhythm_abnormality_detected"}),
                "note": bool(note),
            }.get(key)
            if ok is None:
                ok = (key[4:] in note.tags if note else False) if key.startswith("tag:") else key in codes
            if ok:
                out.append(r)
        return out

    def refresh_list(self) -> None:
        selected = set(self.selected_uuids())
        rows = self.filter_rows(self.archive.recordings(**self.query_kwargs()))
        kw = {k: v for k, v in self.query_kwargs().items() if k != "days"}
        if self.only.currentData() != "all" or self.use_hr.isChecked() or kw:
            # Kalender: nur Tage mit Aufnahmen, die Person/Zeitraum/„Nur“ erfüllen
            days: dict = {}
            for r in self.filter_rows(self.archive.recordings(**kw)):
                d = dt.date.fromisoformat(r["recorded_at_local"][:10])
                days[d] = days.get(d, 0) + 1
            self.calendar.set_recording_days(days, keep_selection=True)
        else:
            self.calendar.set_recording_days(self.archive.recording_days(), keep_selection=True)
        self.model.set_rows(rows, self.person_labels(), self.archive.notes())
        days = sorted(self.calendar.selected_days)
        self.days_label.setText(", ".join(d.isoformat() for d in days) if days else self.tr("No days selected"))
        self._update_calendar_title()
        self.count_label.setText(self.tr("%1 of %2 recordings").replace("%1", str(len(rows))).replace(
            "%2", str(len(self.archive.recordings()))))
        sm = self.table.selectionModel()
        for i, r in enumerate(self.model.rows):
            if r["record_uuid"] in selected:
                sm.select(self.model.index(i, 0),
                          QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        if not sm.hasSelection() and self.model.rows:
            self.table.selectRow(len(self.model.rows) - 1)
        self.show_current()

    def selected_uuids(self) -> list[str]:
        if not self.table.selectionModel():
            return []
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        return [self.model.uuid_at(r) for r in rows if r < len(self.model.rows)]

    def show_current(self) -> None:
        self._update_step_buttons()
        idx = self.table.currentIndex()
        sel = self.table.selectionModel().selectedRows()
        row = idx.row() if idx.isValid() and any(s.row() == idx.row() for s in sel) else (sel[0].row() if sel else -1)
        if row < 0 or row >= len(self.model.rows):
            self.paper.set_signal(None)
            self.overview.set_signal(None)
            self._set_plots(None, 250.0, None, {})
            self.info.setText(self.tr("No recording selected."))
            self.summary.setText(self.tr("No recording selected."))
            self.summary.setToolTip("")
            self.analysis_info.setText("")
            return
        r = self.model.rows[row]
        ecg = self.archive.ecg(r["record_uuid"])
        spec = self.filters.spec()
        results = self.archive.latest_analyses(r["record_uuid"])
        results = self._ordered(results)
        marked = results[0] if results else None  # Markierungen von der ersten Engine der Registry
        beats = marked.beats if marked and self.show_beats.isChecked() else None
        shown = apply(ecg.millivolts, ecg.sample_rate_hz, spec)
        self.paper.set_signal(shown, ecg.sample_rate_hz, beats)
        self.overview.set_signal(shown, ecg.sample_rate_hz, self.scale().invert)
        self._set_plots(shown, ecg.sample_rate_hz, marked.beats if marked else None, marked.waves if marked else {},
                        marked.engine_name if marked else "")
        self._update_overview_window()
        self.analysis_info.setText(self._analysis_html(results, ecg, marked if beats is not None else None))
        mode = ecg.measure_mode
        diag = ", ".join(texts.diagnosis_text(f) for f in ecg.diagnosis.flags)
        warn = ecg.plausibility_warnings()
        t_user, t_dev = self.tr("device user"), self.tr("Device")
        t_find, t_filter = self.tr("Device finding (automatic, not a diagnosis)"), self.tr("Filter")
        sc = self.scale()
        t_scale = self.tr("paper %1, scaled on screen").replace("%1", sc.text())
        if sc.invert:
            t_scale += " · " + self.tr("inverted")
        parts = [
            f"<b>{self.model.data(self.model.index(row, 0))}</b> · {self.model.data(self.model.index(row, 2))} · "
            f"{t_user}: {texts.user_label(formats.USER_SLOT_NAMES.get(r['device_user_slot']))}",
            f"{mode.lead}, {texts.electrodes_text(mode.electrodes)} ({texts.placement_text(mode.placement)}) · "
            f"{ecg.duration_s:.1f} s",
            (f"{t_dev}: HR {ecg.hr}/min · QRS {ecg.qrs_ms} ms · QT {ecg.qt_ms} ms · QTc {ecg.qtc_ms} ms · "
             f"ST {ecg.st_mv:+.2f} mV · PVCs {ecg.pvcs}" if not ecg.diagnosis.poor_signal else ""),
            f"{t_find}: <b>{diag}</b>",
            f"{t_filter}: {texts.filter_text(spec)} · {t_scale}",
        ]
        note = self.archive.note(r["record_uuid"])
        if note:
            t_note = self.tr("Note")
            parts.append(f"{t_note}: <i>{html.escape(texts.note_text(note))}</i>")
        if warn:
            parts.append("<span style='color:#a00'>" + "; ".join(texts.warning_text(w) for w in warn) + "</span>")
        self.info.setText("<br>".join(p for p in parts if p))
        self.summary.setText(self._summary_html(row, ecg, diag, results[0] if results else None, note))
        self.summary.setToolTip(self.summary.text())

    def _summary_html(self, row: int, ecg, diag: str, res, note) -> str:
        """Eine Zeile: Datum, Person, Dauer, Gerätewerte, Gerätebefund, Analyse-Hinweis, Notiz."""
        model = self.model
        parts = [f"<b>{model.data(model.index(row, 0))}</b>", model.data(model.index(row, 2)),
                 f"{ecg.duration_s:.0f} s"]
        if not ecg.diagnosis.poor_signal:
            parts.append(f"HR {ecg.hr}/min · QRS {ecg.qrs_ms} ms · QTc {ecg.qtc_ms} ms")
        color = "" if ecg.diagnosis.regular else " style='color:#b00'"
        parts.append(f"<b{color}>{html.escape(diag)}</b>")
        if res is not None:
            t_hint = self.tr("Analysis")
            parts.append(f"{t_hint}: {html.escape(texts.hints_summary(res))}")
        if note:
            parts.append(f"📝 <i>{html.escape(texts.note_text(note))}</i>")
        return " · ".join(p for p in parts if p)

    def _set_calendar_visible(self, on: bool) -> None:
        """Kalender aus- oder einklappen; die Tagesauswahl bleibt dabei wirksam."""
        self.calendar_body.setVisible(on)
        self.btn_calendar.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.settings.setValue("calendar_collapsed", "false" if on else "true")
        self._update_calendar_title()

    def _update_calendar_title(self) -> None:
        if self.btn_calendar.isChecked():
            self.btn_calendar.setText(self.tr("Calendar (click days to select)"))
        else:
            n = len(self.calendar.selected_days)
            self.btn_calendar.setText(self.tr("Calendar selection: %n day(s) selected", "", n))

    def _set_details_visible(self, on: bool) -> None:
        """Angaben aus- oder einklappen; eingeklappt steht nur die Zusammenfassungszeile da."""
        self.btn_details.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.info.setVisible(on)
        self.analysis_info.setVisible(on)
        self.summary.setVisible(not on)
        self.settings.setValue("details_collapsed", "false" if on else "true")

    @staticmethod
    def _ordered(results: dict) -> list:
        from ..analysis import registry

        order = [e.key for e in registry.engines()]
        return sorted(results.values(), key=lambda r: order.index(r.engine) if r.engine in order else len(order))

    def _analysis_html(self, results: list, ecg, marked) -> str:
        title = texts.analysis_title()
        t_none = self.tr("not analysed yet (toolbar: Analyse …)")
        t_marked = self.tr("marked")
        t_beats = self.tr("%1 beats")
        t_short = self.tr("Heart rate variability from less than 60 s is only indicative.")
        if not results:
            return f"<i>{title}: {t_none}</i>"
        loc = QLocale()

        def num(v, unit="", dec=0):
            return "–" if v is None else f"{loc.toString(float(v), 'f', dec)}{unit}"

        lines = [f"<b>{title}</b>"]
        for res in results:
            m = res.metrics
            vals = [f"HR {num(m.get('hr_bpm'), '/min')}", f"RR {num(m.get('rr_mean_ms'), ' ms')}",
                    f"SDNN {num(m.get('sdnn_ms'), ' ms')}", f"RMSSD {num(m.get('rmssd_ms'), ' ms')}"]
            if m.get("lf_hf") is not None:
                vals.append(f"LF/HF {num(m.get('lf_hf'), '', 2)}")
            for key, label in (("qrs_ms", "QRS"), ("qt_ms", "QT"), ("qtc_bazett_ms", "QTc"), ("pr_ms", "PR")):
                if m.get(key) is not None:
                    vals.append(f"{label} {num(m.get(key), ' ms')}")
            mark = f" · {t_marked}" if marked is res else ""
            lines.append(
                f"{res.engine_name} {res.engine_version}{mark}: {texts.quality_summary(res.quality)} · "
                f"{t_beats.replace('%1', str(m.get('n_beats', 0)))} · " + " · ".join(vals)
                + f"<br>&nbsp;&nbsp;→ <b>{texts.hints_summary(res)}</b>")
        if ecg.duration_s < 60:
            lines.append(f"<small>{t_short}</small>")
        return "<br>".join(lines)

    def _set_large_ecg(self, on: bool) -> None:
        """Große EKG-Ansicht: Auswahl, Kalender und Liste ausblenden (Splitter-Größen bleiben erhalten)."""
        self.upper.setVisible(not on)
        self.settings.setValue("large_ecg", "true" if on else "false")

    def _current_row(self) -> int:
        sel = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        idx = self.table.currentIndex()
        if idx.isValid() and any(s.row() == idx.row() for s in sel):
            return idx.row()
        return sel[0].row() if sel else -1

    def step_recording(self, delta: int) -> None:
        """Vorherige/nächste Aufnahme der Liste anzeigen – auch bei ausgeblendeter Liste."""
        n = len(self.model.rows)
        row = self._current_row()
        target = (n - 1 if delta < 0 else 0) if row < 0 else row + delta
        if 0 <= target < n:
            self.table.selectRow(target)
            self.table.scrollTo(self.model.index(target, 0))

    def _update_step_buttons(self) -> None:
        row, n = self._current_row(), len(self.model.rows)
        self.btn_prev.setEnabled(n > 0 and row != 0)
        self.btn_next.setEnabled(n > 0 and row != n - 1)

    def _toggle_beats(self, on: bool) -> None:
        self.settings.setValue("show_beats", "true" if on else "false")
        self.show_current()

    # ------------------------------------------------------------------ Aktionen

    def analyze(self) -> None:
        sel = self.selected_uuids()
        shown = [r["record_uuid"] for r in self.model.rows]
        all_ = [r["record_uuid"] for r in self.archive.recordings()]
        dlg = AnalysisDialog(self, len(sel), len(shown), len(all_))
        if not dlg.exec():
            return
        keys = dlg.engine_keys()
        if not keys:
            return
        targets = {"selected": sel, "shown": shown, "all": all_}[dlg.scope_key()]
        if dlg.only_missing.isChecked():
            from ..analysis import registry

            have = self.archive.analyzed_engines({k: registry.engine(k).version for k in keys})
            targets = [u for u in targets if not set(keys) <= have.get(u, set())]
        self.run_analysis(targets, keys)

    def run_analysis(self, uuids: list[str], engine_keys: list[str]) -> None:
        if uuids and engine_keys:
            AnalysisRunDialog(self, self.archive, uuids, engine_keys).exec()
            self.show_current()


    def read_device(self, transport: str) -> None:
        set_clock = False
        if transport == "ble":
            ans = QMessageBox.question(
                self, self.tr("Device clock"),
                self.tr("Also set the device clock to this computer's time?\n\n"
                        "This is the only command that writes to the device."),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
            if ans == QMessageBox.Cancel:
                return
            set_clock = ans == QMessageBox.Yes
        known = {}
        for d in self.archive.db.execute("SELECT serial FROM device"):
            known[d[0]] = self.archive.known_record_names(d[0])
        dlg = ReadDialog(self, transport, known, set_clock)
        dlg.exec()
        if dlg.result_data is None:
            if dlg.error and dlg.error != "cancelled":
                QMessageBox.warning(self, self.tr("Read device"), self.tr("Reading failed:") + "\n" + dlg.error)
            return
        res = dlg.result_data
        rep = self.archive.import_download(res)
        lines = [
            self.tr("New recordings: %1").replace("%1", str(len(rep.added))),
            self.tr("Already in archive: %1").replace("%1", str(len(res.skipped))),
        ]
        if res.missing:
            lines.append(self.tr("Not retrievable: %1").replace("%1", ", ".join(res.missing)))
        if rep.conflicts:
            lines.append(self.tr("Conflicts (same recording, different content – nothing overwritten): %1")
                         .replace("%1", ", ".join(rep.conflicts)))
        for name, err in rep.errors.items():
            lines.append(f"{name}: {err}")
        for name, ws in rep.warnings.items():
            lines.append(f"{name}: " + "; ".join(texts.warning_text(w) for w in ws))
        if len(res.records) >= formats.DEVICE_CAPACITY - 10:
            lines.append(self.tr("Device memory: %1 of %2 recordings used.").replace("%1", str(len(res.records)))
                         .replace("%2", str(formats.DEVICE_CAPACITY)))
        if any(r.user_slot == 0 for r in res.records if r.record_name in res.files):
            lines.append(self.tr("Recordings from single-user mode are not assigned to a person yet. "
                                 "Select them and use the context menu to assign them."))
        if rep.added and auto_analyze(self.settings):
            from ..analysis import registry

            self.run_analysis(rep.added, [e.key for e in registry.available_engines()])
        self.refresh()
        QMessageBox.information(self, self.tr("Read device"), "\n".join(lines))

    def report(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from .report import create_report

        sel = self.selected_uuids()
        shown = [r["record_uuid"] for r in self.model.rows]
        all_ = [r["record_uuid"] for r in self.archive.recordings()]
        dlg = ReportDialog(self, len(sel), len(shown), len(all_), self.filters.spec())
        if not dlg.exec():
            return
        uuids = {"selected": sel, "shown": shown, "all": all_}[dlg.scope_key()]
        try:
            path = create_report(self.archive, uuids, dlg.target.text(), dlg.variant_key(), dlg.spec(),
                                 add_trend=dlg.add_trend.isChecked(),
                                 include_analysis=dlg.with_analysis.isChecked(), scale=self.scale(),
                                 with_plots=dlg.with_plots.isChecked())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, self.tr("Report"), str(e))
            return
        if dlg.open_after.isChecked():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:
            QMessageBox.information(self, self.tr("Report"), self.tr("Report saved:\n%1").replace("%1", str(path)))

    def export(self) -> None:
        sel = self.selected_uuids()
        shown = [r["record_uuid"] for r in self.model.rows]
        all_ = [r["record_uuid"] for r in self.archive.recordings()]
        dlg = ExportDialog(self, len(sel), len(shown), len(all_), self.filters.spec())
        if not dlg.exec():
            return
        uuids = {"selected": sel, "shown": shown, "all": all_}[dlg.scope_key()]
        fmts = dlg.formats()
        if not fmts:
            return
        try:
            res = export_recordings(self.archive, uuids, dlg.target.text(), fmts, dlg.spec(),
                                    include_analysis=dlg.with_analysis.isChecked())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, self.tr("Export"), str(e))
            return
        QMessageBox.information(self, self.tr("Export"), self.tr("%1 recordings exported to\n%2")
                                .replace("%1", str(res.count)).replace("%2", str(res.directory)))

    def _context_menu(self, pos) -> None:
        uuids = self.selected_uuids()
        if not uuids:
            return
        menu = QMenu(self)
        assign = menu.addMenu(self.tr("Assign %n recording(s) to", "", len(uuids)))
        for pid, label in self.person_labels().items():
            assign.addAction(label, lambda pid=pid: self.assign(uuids, pid))
        assign.addSeparator()
        assign.addAction(self.tr("(not assigned)"), lambda: self.assign(uuids, None))
        if len(uuids) == 1:
            menu.addAction(self.tr("Assignment history …"), lambda: self.show_history(uuids[0]))
            menu.addAction(self.tr("Note …"), self.edit_note)
        if len(uuids) >= 2:
            menu.addAction(self.tr("Compare …"), self.compare)
        menu.addSeparator()
        menu.addAction(self.tr("Analyse …"), self.analyze)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def show_trend(self):
        from .trend import TrendDialog

        dlg = getattr(self, "_trend_dialog", None)
        if dlg is None:
            dlg = self._trend_dialog = TrendDialog(self)
            dlg.record_clicked.connect(self.select_uuid)
        else:
            dlg.update_from_list()
        dlg.show()
        dlg.raise_()
        return dlg

    def select_uuid(self, uuid: str) -> None:
        for i, r in enumerate(self.model.rows):
            if r["record_uuid"] == uuid:
                self.table.selectRow(i)
                self.table.scrollTo(self.model.index(i, 0))
                return

    def compare(self):
        from .compare import CompareDialog

        uuids = self.selected_uuids()
        if len(uuids) < 2:
            QMessageBox.information(self, self.tr("Compare"), self.tr("Select two recordings in the list."))
            return None
        labels = {r["record_uuid"]: self.person_labels().get(r["person_id"], "") for r in self.model.rows}
        dlg = CompareDialog(self, uuids, self.filters.spec(), self.scale(), labels)
        dlg.show()
        return dlg

    def edit_note(self) -> None:
        row = self._current_row()
        if row < 0:
            return
        uid = self.model.uuid_at(row)
        dlg = NoteDialog(self, self.model.data(self.model.index(row, 0)), self.archive.note(uid))
        if dlg.exec():
            text, tags = dlg.values()
            self.archive.set_note(uid, text, tags)
            self.refresh_list()

    def assign(self, uuids: list[str], person_id: int | None) -> None:
        note, ok = QInputDialog.getText(self, self.tr("Assign"), self.tr("Reason (optional):"))
        if not ok:
            return
        self.archive.assign(uuids, person_id, note=note.strip() or None)
        self.refresh_list()

    def show_history(self, uuid: str) -> None:
        labels = self.person_labels()
        src = {"device": self.tr("device"), "manual": self.tr("manual")}
        lines = []
        for h in self.archive.history(uuid):
            when = dt.datetime.fromisoformat(h["changed_at"]).astimezone().strftime("%Y-%m-%d %H:%M:%S")
            old = labels.get(h["old_person_id"], "–")
            new = labels.get(h["new_person_id"], "–")
            lines.append(f"{when}  [{src.get(h['source'], h['source'])}]  {old} → {new}"
                         + (f"  – {h['note']}" if h["note"] else ""))
        QMessageBox.information(self, self.tr("Assignment history"), "\n".join(lines))

    def edit_persons(self) -> None:
        PersonsDialog(self, self.archive).exec()
        self.refresh()

    def edit_settings(self) -> None:
        SettingsDialog(self, self.archive, self.settings).exec()
