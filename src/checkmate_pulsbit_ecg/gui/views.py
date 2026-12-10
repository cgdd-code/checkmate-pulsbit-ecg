"""Widgets: EKG-Papieransicht, Kalender mit Tagesauswahl, Filterleiste."""

from __future__ import annotations

import datetime as dt

import numpy as np
from PySide6.QtCore import QDate, QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QTextCharFormat
from PySide6.QtWidgets import (
    QCalendarWidget, QCheckBox, QComboBox, QHBoxLayout, QLabel, QSpinBox, QWidget,
)

from ..dsp.filters import PROFILES, FilterSpec
from . import paper

MARGIN_MM = 4.0


class EcgPaperView(QWidget):
    """Zeigt eine Aufnahme auf Millimeterpapier, Zeilen à 10 s (in einer QScrollArea verwenden)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mv: np.ndarray | None = None
        self._beats: np.ndarray | None = None
        self._fs = 250.0
        self._zoom = 1.0
        self._fit_width: int | None = None  # verfügbare Breite in Pixeln, wenn „An Fensterbreite anpassen“ aktiv
        self.setAutoFillBackground(False)

    def set_signal(self, mv: np.ndarray | None, fs: float = 250.0, beats=None) -> None:
        self._mv, self._fs = mv, fs
        self._beats = None if beats is None else np.asarray(beats, dtype=int)
        self._relayout()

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
        w, h = paper.strip_size_mm(max(n, 1), self._fs)
        return w + 2 * MARGIN_MM, h + 2 * MARGIN_MM

    def sizeHint(self) -> QSize:
        w, h = self._size_mm()
        k = self.px_per_mm()
        return QSize(int(w * k) + 1, int(h * k) + 1)

    def _relayout(self) -> None:
        self.resize(self.sizeHint())
        self.updateGeometry()
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(245, 245, 245))
        if self._mv is None:
            return
        p.setRenderHint(QPainter.Antialiasing)
        k = self.px_per_mm()
        p.scale(k, k)
        paper.paint_strips(p, QPointF(MARGIN_MM, MARGIN_MM), self._mv, self._fs, screen=True, beats=self._beats)
        p.end()


class DayCalendar(QCalendarWidget):
    """Monatsblatt: Tage mit Aufnahmen markiert; Klick wählt Tage an/ab (Mehrfachauswahl)."""

    days_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setGridVisible(True)
        self.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self._days: dict[dt.date, int] = {}
        self.selected_days: set[dt.date] = set()
        self.clicked.connect(self._toggle)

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
        self.setDateTextFormat(QDate(), QTextCharFormat())  # alles zurücksetzen
        for d in self._days:
            f = QTextCharFormat()
            f.setFontWeight(700)
            if d in self.selected_days:
                f.setBackground(QColor(190, 50, 50))
                f.setForeground(QColor(255, 255, 255))
            else:
                f.setBackground(QColor(250, 205, 205))
            self.setDateTextFormat(QDate(d.year, d.month, d.day), f)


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
