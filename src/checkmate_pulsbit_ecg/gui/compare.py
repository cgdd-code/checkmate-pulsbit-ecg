"""Vergleich zweier Aufnahmen: Kurven untereinander auf gleichem Papier (mit Messzirkel) und die Mittelwertschläge
übereinander. Hinweis, keine Diagnose."""

from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QDialog, QLabel, QScrollArea, QSplitter, QVBoxLayout, QWidget

from ..dsp import beats as beatmod
from ..dsp.filters import FilterSpec, apply
from . import paper, plots
from .views import EcgPaperView, MmCanvas


class CompareDialog(QDialog):
    def __init__(self, main, uuids: list[str], spec: FilterSpec, scale: paper.Scale, labels: dict[str, str]):
        super().__init__(main)
        self.setWindowTitle(self.tr("Compare recordings"))
        self.resize(1250, 860)
        self.archive = main.archive
        self.uuids = uuids[:2]
        self.views: list[EcgPaperView] = []
        self.scrolls: list[QScrollArea] = []
        self.medians: list[tuple] = []  # (t_ms, median, Legende)
        splitter = QSplitter(Qt.Vertical)
        for uid in self.uuids:
            ecg = self.archive.ecg(uid)
            row = self.archive.recordings(uuids=[uid])[0]
            when = dt.datetime.fromisoformat(row["recorded_at_local"]).strftime("%Y-%m-%d %H:%M")
            name = f"{when} · {labels.get(uid, '')}"
            mv = apply(ecg.millivolts, ecg.sample_rate_hz, spec)
            results = main._ordered(self.archive.latest_analyses(uid))
            marked = results[0] if results else None
            view = EcgPaperView()
            view.set_scale(scale)
            view.set_signal(mv, ecg.sample_rate_hz, marked.beats if marked else None)
            caliper = QLabel(self.tr("Caliper: drag on the ECG"))
            view.caliper_changed.connect(
                lambda v, c=caliper: c.setText(self.tr("Caliper: %1").replace("%1", EcgPaperView.caliper_text(*v))
                                               if v else self.tr("Caliper: drag on the ECG")))
            scroll = QScrollArea()
            scroll.setWidget(view)
            scroll.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            scroll.viewport().installEventFilter(self)
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            head = QLabel(f"<b>{name}</b>")
            bl.addWidget(head)
            bl.addWidget(scroll, 1)
            bl.addWidget(caliper)
            splitter.addWidget(box)
            self.views.append(view)
            self.scrolls.append(scroll)
            if marked and len(marked.beats) >= 3:
                sign = -1.0 if scale.invert else 1.0
                bs = beatmod.beat_matrix(sign * mv, ecg.sample_rate_hz, marked.beats)
                if bs.median is not None:
                    self.medians.append((bs.t_ms, bs.median, name))
        self.median_view = MmCanvas(self._paint_medians, width_mm=120, height_mm=70)
        med = QWidget()
        ml = QVBoxLayout(med)
        ml.setContentsMargins(0, 0, 0, 0)
        t_med = self.tr("Median beats on top of each other")
        ml.addWidget(QLabel(f"<b>{t_med}</b>"))
        ml.addWidget(self.median_view, 1)
        splitter.addWidget(med)
        splitter.setSizes([260, 260, 320])
        lay = QVBoxLayout(self)
        lay.addWidget(splitter, 1)
        note = QLabel(self.tr("Same paper scale for both recordings. The median beats are aligned at the R peak; "
                              "compare e.g. QRS width, ST segment and T wave. Hint, not a diagnosis."))
        note.setWordWrap(True)
        lay.addWidget(note)

    def _paint_medians(self, p, rect) -> None:
        if len(self.medians) < 2:
            plots.no_data(p, rect, self.tr("Both recordings need an automatic analysis (toolbar: Analyse …)."))
            return
        plots.paint_median_beat(p, rect, None, True, others=list(self.medians))

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Resize:
            for view, scroll in zip(self.views, self.scrolls):
                if obj is scroll.viewport():
                    view.set_fit_width(scroll.viewport().width())
        return super().eventFilter(obj, event)
