"""Verlauf je Person: Messwerte über Wochen und Monate als Diagramme (Fenster und PDF-Bericht).

Gerätewerte (HF, QTc, QRS, ST) und aus der Analyse RMSSD; rot markiert sind Aufnahmen mit Rhythmus-Hinweis oder
auffälligem Gerätebefund, ein Ring kennzeichnet Notizen/Symptome. Hinweis, keine Diagnose.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from PySide6.QtCore import QCoreApplication, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..archive import Archive
from ..device import formats
from . import plots
from .views import MmCanvas


@dataclass
class TrendData:
    uuids: list[str] = field(default_factory=list)
    times: list[dt.datetime] = field(default_factory=list)
    series: list[tuple[str, str, list[float | None]]] = field(default_factory=list)  # (Titel, Einheit, Werte)
    alert: list[bool] = field(default_factory=list)
    symptom: list[bool] = field(default_factory=list)
    n_device_abnormal: int = 0
    n_hint: int = 0
    n_note: int = 0


def trend_data(archive: Archive, rows) -> TrendData:
    """Verlaufsdaten aus Aufnahmezeilen (``archive.recordings``), zeitlich sortiert."""
    rows = sorted(rows, key=lambda r: r["recorded_at_local"])
    hints = archive.hint_codes()
    notes = archive.notes()
    d = TrendData()
    hr, qtc, qrs, st, rmssd = [], [], [], [], []
    for r in rows:
        uid = r["record_uuid"]
        diag = formats.DeviceDiagnosis(r["diagnosis"])
        poor = diag.poor_signal
        d.uuids.append(uid)
        d.times.append(dt.datetime.fromisoformat(r["recorded_at_local"]))
        hr.append(None if poor else r["hr"])
        qtc.append(None if poor else r["qtc_ms"])
        qrs.append(None if poor else r["qrs_ms"])
        st.append(None if poor else r["st_mv"])
        latest = archive.latest_analyses(uid)
        vals = [a.metrics.get("rmssd_ms") for a in latest.values() if a.quality.ok]
        rmssd.append(next((v for v in vals if v is not None), None))
        has_hint = bool(hints.get(uid, set()) - {"no_rhythm_abnormality_detected"})
        d.alert.append(has_hint or not diag.regular)
        d.symptom.append(bool(notes.get(uid)))
        d.n_device_abnormal += not diag.regular
        d.n_hint += has_hint
        d.n_note += bool(notes.get(uid))
    d.series = [
        (QCoreApplication.translate("Trend", "Heart rate (device)"), "/min", hr),
        (QCoreApplication.translate("Trend", "QTc (device)"), "ms", qtc),
        (QCoreApplication.translate("Trend", "QRS (device)"), "ms", qrs),
        (QCoreApplication.translate("Trend", "ST (device)"), "mV", st),
        (QCoreApplication.translate("Trend", "RMSSD (analysis)"), "ms", rmssd),
    ]
    return d


def summary_text(d: TrendData) -> str:
    n = len(d.uuids)
    if not n:
        return QCoreApplication.translate("Trend", "No recordings in the list.")

    def pct(k):
        return f"{k} ({k * 100 / n:.0f} %)"

    first, last = d.times[0].strftime("%Y-%m-%d"), d.times[-1].strftime("%Y-%m-%d")
    return (QCoreApplication.translate("Trend", "%1 recordings from %2 to %3 · device finding not regular: %4 · "
                                                "analysis hint: %5 · with note/symptom: %6")
            .replace("%1", str(n)).replace("%2", first).replace("%3", last).replace("%4", pct(d.n_device_abnormal))
            .replace("%5", pct(d.n_hint)).replace("%6", pct(d.n_note)))


def paint_trends(p: QPainter, rect: QRectF, d: TrendData, screen: bool = True, columns: int = 2,
                 selected: int | None = None) -> list[tuple[int, QPointF]]:
    """Alle Verlaufsdiagramme im Raster; gibt (Index, Punkt in mm) für Mausklicks zurück."""
    rows = (len(d.series) + columns - 1) // columns
    w = (rect.width() - (columns - 1) * 4) / columns
    h = (rect.height() - (rows - 1) * 3) / rows
    hits = []
    for k, (title, unit, values) in enumerate(d.series):
        r, c = divmod(k, columns)
        box = QRectF(rect.x() + c * (w + 4), rect.y() + r * (h + 3), w, h)
        hits += plots.paint_trend(p, box, d.times, values, title, unit, d.alert, d.symptom, screen, selected)
    return hits


class TrendDialog(QDialog):
    """Verlauf der Aufnahmen der aktuellen Liste (Person, Zeitraum, Filter „Nur“); Klick auf einen Punkt wählt die
    Aufnahme im Hauptfenster."""

    record_clicked = Signal(str)

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle(self.tr("Trend"))
        self.resize(1100, 760)
        self.data = TrendData()
        self._hits: list[tuple[int, QPointF]] = []
        self._selected: int | None = None
        self.title = QLabel()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.canvas = MmCanvas(self._paint, width_mm=240, height_mm=170)
        self.canvas.clicked_mm.connect(self._clicked)
        legend = QLabel(self.tr("Red: analysis hint or device finding not regular · ring: note/symptom · click a "
                                "point to show the recording. Hint, not a diagnosis."))
        legend.setWordWrap(True)
        refresh = QPushButton(self.tr("Update from list"))
        refresh.clicked.connect(self.update_from_list)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(refresh)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.summary)
        lay.addWidget(self.canvas, 1)
        lay.addWidget(legend)
        self.update_from_list()

    def update_from_list(self) -> None:
        m = self.main
        self.data = trend_data(m.archive, m.model.rows)
        t_person, t_only = self.tr("Person:"), self.tr("Only:")
        self.title.setText(f"<b>{t_person} {m.person.currentText()}</b> · {t_only} {m.only.currentText()}")
        self.summary.setText(summary_text(self.data))
        self._selected = None
        self.canvas.update()

    def _paint(self, p: QPainter, rect: QRectF) -> None:
        if not self.data.uuids:
            plots.no_data(p, rect, summary_text(self.data))
            self._hits = []
            return
        self._hits = paint_trends(p, rect, self.data, True, 2, self._selected)

    def _clicked(self, pt: QPointF) -> None:
        best = min(self._hits, key=lambda h: (h[1].x() - pt.x()) ** 2 + (h[1].y() - pt.y()) ** 2, default=None)
        if best is None or (best[1].x() - pt.x()) ** 2 + (best[1].y() - pt.y()) ** 2 > 9:
            return
        self._selected = best[0]
        self.canvas.update()
        self.record_clicked.emit(self.data.uuids[best[0]])
