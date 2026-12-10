"""Widgets: EKG-Papieransicht, Kalender mit Tagesauswahl, Filterleiste."""

from __future__ import annotations

import datetime as dt

import numpy as np
from PySide6.QtCore import QDate, QEvent, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QCalendarWidget, QCheckBox, QComboBox, QHBoxLayout, QLabel, QSpinBox, QTableView, QToolTip, QWidget,
)

from ..dsp.filters import PROFILES, FilterSpec
from . import paper

MARGIN_MM = 4.0


class EcgPaperView(QWidget):
    """Zeigt eine Aufnahme auf Millimeterpapier (in einer QScrollArea verwenden), mit Messzirkel.

    Messzirkel: auf dem Papier ziehen → Δt (ms), Frequenz (/min) und ΔmV; Klick ohne Ziehen oder Esc löscht ihn.
    """

    CALIPER = QColor(0, 110, 190)
    caliper_changed = Signal(object)  # (dt_s, dmv) oder None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mv: np.ndarray | None = None
        self._beats: np.ndarray | None = None
        self._fs = 250.0
        self._zoom = 1.0
        self._fit_width: int | None = None  # verfügbare Breite in Pixeln, wenn „An Fensterbreite anpassen“ aktiv
        self._scale = paper.DEFAULT_SCALE
        self._cal: tuple[QPointF, QPointF] | None = None  # Messzirkel in mm (Papierkoordinaten)
        self.setAutoFillBackground(False)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setCursor(Qt.CrossCursor)

    def set_signal(self, mv: np.ndarray | None, fs: float = 250.0, beats=None) -> None:
        self._mv, self._fs = mv, fs
        self._beats = None if beats is None else np.asarray(beats, dtype=int)
        self.clear_caliper()
        self._relayout()

    def set_scale(self, scale: paper.Scale) -> None:
        if scale != self._scale:
            self._scale = scale
            self.clear_caliper()
            self._relayout()

    def scale(self) -> paper.Scale:
        return self._scale

    def set_zoom(self, zoom: float) -> None:
        self._zoom = zoom
        self._relayout()

    def set_fit_width(self, width_px: int | None) -> None:
        """Breite vorgeben (Papier füllt sie aus) oder ``None`` für Zoom bezogen auf Echtgröße."""
        if width_px != self._fit_width:
            self._fit_width = width_px
            self._relayout()

    def px_per_mm(self) -> float:
        if self._fit_width:
            return max(0.5, (self._fit_width - 2) / self._size_mm()[0])  # -2 px: keine waagrechte Bildlaufleiste durch Rundung
        return self.real_px_per_mm() * self._zoom

    def real_px_per_mm(self) -> float:
        # physikalische DPI beziehen sich auf Gerätepixel; Qt zeichnet in logischen Pixeln (Retina: Faktor 2)
        scr = self.screen()
        dpi = scr.physicalDotsPerInch() / scr.devicePixelRatio() if scr else 96.0
        if not 50 <= dpi <= 300:
            dpi = 96.0
        return dpi / 25.4

    def _size_mm(self) -> tuple[float, float]:
        n = 0 if self._mv is None else len(self._mv)
        w, h = paper.strip_size_mm(max(n, 1), self._fs, scale=self._scale)
        return w + 2 * MARGIN_MM, h + 2 * MARGIN_MM

    def sizeHint(self) -> QSize:
        w, h = self._size_mm()
        k = self.px_per_mm()
        return QSize(int(w * k) + 1, int(h * k) + 1)

    def _relayout(self) -> None:
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def time_to_px(self, t_s: float) -> tuple[float, float]:
        """Zeitpunkt → Pixel (x, y oben in der Zeile); zum Hinscrollen von außen (Übersichtszeile)."""
        sc = self._scale
        row = int(t_s // sc.row_seconds)
        x = MARGIN_MM + paper.LEFT_MM + (t_s - row * sc.row_seconds) * sc.speed_mm_s
        y = MARGIN_MM + row * sc.row_height()
        k = self.px_per_mm()
        return x * k, y * k

    # --- Messzirkel -------------------------------------------------------------------------------

    def _to_mm(self, pos) -> QPointF:
        k = self.px_per_mm()
        return QPointF(pos.x() / k - MARGIN_MM, pos.y() / k - MARGIN_MM)

    def caliper(self) -> tuple[float, float] | None:
        """(Δt in s, ΔmV) des Messzirkels oder ``None``."""
        if self._cal is None or self._mv is None:
            return None
        a = paper.locate(self._cal[0].x(), self._cal[0].y(), len(self._mv), self._fs, self._scale)
        b = paper.locate(self._cal[1].x(), self._cal[1].y(), len(self._mv), self._fs, self._scale)
        if a is None or b is None:
            return None
        return abs(b[1] - a[1]), b[2] - a[2]

    @staticmethod
    def caliper_text(dt_s: float, dmv: float) -> str:
        ms = dt_s * 1000
        rate = f" · {60000 / ms:.0f}/min" if ms >= 200 else ""
        return f"{ms:.0f} ms{rate} · {dmv:+.2f} mV"

    def clear_caliper(self) -> None:
        if self._cal is not None:
            self._cal = None
            self.caliper_changed.emit(None)
            self.update()

    def mousePressEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton and self._mv is not None:
            pt = self._to_mm(e.position())
            self._cal = (pt, pt)
            self.update()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:  # noqa: N802
        if self._cal is not None and e.buttons() & Qt.LeftButton:
            self._cal = (self._cal[0], self._to_mm(e.position()))
            self.caliper_changed.emit(self.caliper())
            self.update()

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if self._cal is not None:
            a, b = self._cal
            if abs(a.x() - b.x()) < 0.5 and abs(a.y() - b.y()) < 0.5:
                self.clear_caliper()
            else:
                self.caliper_changed.emit(self.caliper())
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if e.key() == Qt.Key_Escape and self._cal is not None:
            self.clear_caliper()
            return
        super().keyPressEvent(e)

    def _paint_caliper(self, p: QPainter) -> None:
        val = self.caliper()
        if self._cal is None or val is None:
            return
        a, b = (QPointF(q.x() + MARGIN_MM, q.y() + MARGIN_MM) for q in self._cal)
        pen = QPen(self.CALIPER)
        pen.setCosmetic(True)
        pen.setWidthF(1.5)
        p.setPen(pen)
        p.drawLine(QPointF(a.x(), a.y()), QPointF(b.x(), a.y()))  # waagrecht: Zeit
        p.drawLine(QPointF(b.x(), a.y()), b)  # senkrecht: Spannung
        for q in (a, QPointF(b.x(), a.y())):
            p.drawLine(QPointF(q.x(), q.y() - 2), QPointF(q.x(), q.y() + 2))
        font = QFont()
        font.setPixelSize(3)
        font.setBold(True)
        p.setFont(font)
        text = self.caliper_text(*val)
        r = QRectF(min(a.x(), b.x()), a.y() - 6.5, 70, 4.5)
        p.fillRect(QRectF(r.x(), r.y(), p.fontMetrics().horizontalAdvance(text) + 1.5, r.height()),
                   QColor(255, 255, 255, 220))
        p.drawText(r.adjusted(0.6, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, text)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(245, 245, 245))
        if self._mv is None:
            return
        p.setRenderHint(QPainter.Antialiasing)
        k = self.px_per_mm()
        p.scale(k, k)
        paper.paint_strips(p, QPointF(MARGIN_MM, MARGIN_MM), self._mv, self._fs, screen=True, beats=self._beats,
                           scale=self._scale)
        self._paint_caliper(p)
        p.end()


class DayCalendar(QCalendarWidget):
    """Monatsblatt: Tage mit Aufnahmen hellrot; Klick wählt Tage an/ab (Mehrfachauswahl), gewählte Tage mit Haken.

    Die Zellen werden selbst gezeichnet, damit die blaue Qt-Hervorhebung des zuletzt angeklickten Datums nicht mit
    der eigenen Tagesauswahl verwechselt wird.
    """

    days_changed = Signal()

    RECORD_BG = QColor(250, 205, 205)
    SELECTED_BG = QColor(240, 160, 160)
    CHECK = QColor(20, 120, 50)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setGridVisible(True)
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self._days: dict[dt.date, int] = {}
        self.selected_days: set[dt.date] = set()
        self.clicked.connect(self._toggle)
        self._view = self.findChild(QTableView)
        if self._view is not None:
            self._view.viewport().installEventFilter(self)

    def set_recording_days(self, days: dict[dt.date, int]) -> None:
        self._days = days
        self.selected_days &= set(days)
        self._refresh()

    def clear_days(self) -> None:
        self.selected_days.clear()
        self._refresh()
        self.days_changed.emit()

    def _toggle(self, qd: QDate) -> None:
        d = dt.date(qd.year(), qd.month(), qd.day())
        if d not in self._days:
            return
        self.selected_days ^= {d}
        self._refresh()
        self.days_changed.emit()

    def _refresh(self) -> None:
        self.updateCells()

    def paintCell(self, painter: QPainter, rect: QRect, date: QDate) -> None:
        d = dt.date(date.year(), date.month(), date.day())
        n = self._days.get(d, 0)
        selected = d in self.selected_days
        other_month = date.month() != self.monthShown()
        pal = self.palette()
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        bg = self.SELECTED_BG if selected else self.RECORD_BG if n else pal.color(QPalette.Base)
        painter.fillRect(rect, bg)
        if selected:
            pen = QPen(self.CHECK)
            pen.setWidthF(1.5)
            painter.setPen(pen)
            painter.drawRect(QRectF(rect).adjusted(0.75, 0.75, -0.75, -0.75))
        elif date == QDate.currentDate():
            painter.setPen(QPen(pal.color(QPalette.Highlight), 1))
            painter.drawRect(rect.adjusted(1, 1, -2, -2))
        f = QFont(self.font())
        f.setBold(bool(n))
        painter.setFont(f)
        if other_month:
            color = pal.color(QPalette.Disabled, QPalette.Text)
        elif date.dayOfWeek() >= 6:
            color = QColor(190, 30, 30)
        else:
            color = pal.color(QPalette.Text)
        painter.setPen(color)
        painter.drawText(rect, Qt.AlignCenter, str(date.day()))
        if selected:  # Haken oben rechts
            s = max(7.0, min(rect.width(), rect.height()) * 0.5)
            x0, y0 = rect.right() - s - 1.5, rect.top() + 1.5
            path = QPainterPath(QPointF(x0, y0 + s * 0.55))
            path.lineTo(x0 + s * 0.38, y0 + s * 0.9)
            path.lineTo(x0 + s, y0 + s * 0.1)
            pen = QPen(self.CHECK, max(2.0, s * 0.22), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawPath(path)
        painter.restore()

    def eventFilter(self, obj, e) -> bool:
        """Tooltip „n Aufnahmen“ über Tagen mit Aufnahmen."""
        if e.type() == QEvent.ToolTip and self._view is not None and obj is self._view.viewport():
            idx = self._view.indexAt(e.pos())
            d = self._date_at(idx.row(), idx.column()) if idx.isValid() else None
            if d and self._days.get(d):
                QToolTip.showText(e.globalPos(), self.tr("%n recording(s)", "", self._days[d]), self._view)
            else:
                QToolTip.hideText()
            return True
        return super().eventFilter(obj, e)

    def _date_at(self, row: int, col: int) -> dt.date | None:
        """Datum einer Zelle der Monatsansicht (Zeile 0 = Wochentagsköpfe)."""
        if row < 1:
            return None
        first = dt.date(self.yearShown(), self.monthShown(), 1)
        fdow = self.firstDayOfWeek().value  # Qt: 1 = Montag … 7 = Sonntag
        offset = (first.isoweekday() - fdow) % 7
        if offset == 0:
            offset = 7  # Qt zeigt dann eine ganze Vormonatswoche
        start = first - dt.timedelta(days=offset)
        return start + dt.timedelta(days=(row - 1) * 7 + col)


class FilterBar(QWidget):
    """Profilwahl + einzeln schaltbare Filter (docs/07 R-FIL-1)."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.profile = QComboBox()
        self._profiles = [("raw", self.tr("Raw")), ("monitor", self.tr("Monitor")),
                          ("diagnostic", self.tr("Diagnostic")), ("custom", self.tr("Custom"))]
        for key, label in self._profiles:
            self.profile.addItem(label, key)
        self.hp = QComboBox()
        for v, label in ((None, self.tr("off")), (0.05, "0.05 Hz"), (0.5, "0.5 Hz")):
            self.hp.addItem(label, v)
        self.median = QCheckBox(self.tr("Median baseline"))
        self.lp = QComboBox()
        for v, label in ((None, self.tr("off")), (40.0, "40 Hz"), (100.0, "100 Hz")):
            self.lp.addItem(label, v)
        self.notch = QComboBox()
        for v, label in ((None, self.tr("off")), (50.0, "50 Hz"), (60.0, "60 Hz")):
            self.notch.addItem(label, v)
        self.smooth = QSpinBox()
        self.smooth.setRange(0, 15)
        self.smooth.setSpecialValueText(self.tr("off"))
        self.smooth.setMinimumWidth(self.smooth.fontMetrics().horizontalAdvance(self.tr("off")) + 48)
        for w in (QLabel(self.tr("Filter:")), self.profile, QLabel(self.tr("High-pass")), self.hp, self.median,
                  QLabel(self.tr("Low-pass")), self.lp, QLabel(self.tr("Mains")), self.notch,
                  QLabel(self.tr("Smoothing")), self.smooth):
            lay.addWidget(w)
        lay.addStretch(1)
        self.profile.currentIndexChanged.connect(self._on_profile)
        for w in (self.hp, self.lp, self.notch):
            w.currentIndexChanged.connect(self._on_detail)
        self.median.toggled.connect(self._on_detail)
        self.smooth.valueChanged.connect(self._on_detail)

    def spec(self) -> FilterSpec:
        return FilterSpec(highpass_hz=self.hp.currentData(), median_baseline=self.median.isChecked(),
                          lowpass_hz=self.lp.currentData(), notch_hz=self.notch.currentData(),
                          smooth_samples=self.smooth.value())

    def profile_key(self) -> str:
        return self.profile.currentData()

    def set_profile(self, key: str) -> None:
        self.profile.setCurrentIndex(max(0, self.profile.findData(key)))

    def _on_profile(self) -> None:
        key = self.profile.currentData()
        if key in PROFILES:
            s = PROFILES[key]
            widgets = (self.hp, self.lp, self.notch, self.median, self.smooth)
            for w in widgets:
                w.blockSignals(True)
            self.hp.setCurrentIndex(self.hp.findData(s.highpass_hz))
            self.lp.setCurrentIndex(self.lp.findData(s.lowpass_hz))
            self.notch.setCurrentIndex(self.notch.findData(s.notch_hz))
            self.median.setChecked(s.median_baseline)
            self.smooth.setValue(s.smooth_samples)
            for w in widgets:
                w.blockSignals(False)
        self.changed.emit()

    def _on_detail(self) -> None:
        spec = self.spec()
        key = next((k for k, v in PROFILES.items() if v == spec), "custom")
        self.profile.blockSignals(True)
        self.profile.setCurrentIndex(self.profile.findData(key))
        self.profile.blockSignals(False)
        self.changed.emit()
