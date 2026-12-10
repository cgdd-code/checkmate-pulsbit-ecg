"""Diagramme in Millimetern (wie ``paper.py``): Mittelwertschlag, Tachogramm, Poincaré, RR-Histogramm, Verlauf.

Der Aufrufer skaliert den QPainter auf 1 Einheit = 1 mm; dieselben Routinen zeichnen Bildschirm und PDF-Bericht.
Alles sind Darstellungen der Analyse (Hinweis, keine Diagnose); die Daten selbst bleiben unverändert.
"""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
from PySide6.QtCore import QCoreApplication, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen

from ..dsp.beats import BeatSet, poincare_sd
from . import paper

AXIS = QColor(90, 90, 90)
GRID = QColor(225, 225, 225)
POINT = QColor(20, 90, 200)
PREMATURE = QColor(230, 120, 0)
ALERT = QColor(200, 30, 30)
FAINT = QColor(150, 150, 150, 70)
COMPARE = (QColor(0, 0, 0), QColor(200, 30, 30), QColor(20, 90, 200))
WAVE_MARKS = {"p_onsets": "P", "p_peaks": "P", "r_onsets": "Q", "r_offsets": "S", "t_peaks": "T", "t_offsets": "T"}


def _pen(color: QColor, width_mm: float, screen: bool) -> QPen:
    pen = QPen(color)
    if screen:
        pen.setCosmetic(True)
        pen.setWidthF(max(1.0, width_mm * 8))
    else:
        pen.setWidthF(width_mm)
    return pen


def _font(px: float, bold: bool = False) -> QFont:
    f = QFont()
    f.setPixelSize(max(1, round(px)))
    f.setBold(bold)
    return f


def _nice_step(span: float, n: int = 5) -> float:
    if span <= 0:
        return 1.0
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


class Axes:
    """Rechteck mit Achsen; bildet Datenwerte auf mm ab."""

    def __init__(self, p: QPainter, rect: QRectF, x0: float, x1: float, y0: float, y1: float, screen: bool,
                 title: str = "", xlabel: str = "", ylabel: str = "", xfmt=None, square: bool = False):
        self.p, self.screen = p, screen
        left, bottom, top = 11.0, 8.0, 6.0 if title else 2.0
        inner = QRectF(rect.x() + left, rect.y() + top, rect.width() - left - 2, rect.height() - top - bottom)
        if square:
            side = min(inner.width(), inner.height())
            inner = QRectF(inner.x(), inner.y(), side, side)
        self.r = inner
        self.x0, self.x1 = x0, x1 if x1 > x0 else x0 + 1
        self.y0, self.y1 = y0, y1 if y1 > y0 else y0 + 1
        p.save()
        p.fillRect(inner, QColor(255, 255, 255))
        p.setFont(_font(2.6, True))
        p.setPen(AXIS)
        if title:
            p.drawText(QRectF(rect.x(), rect.y(), rect.width(), 5), Qt.AlignLeft | Qt.AlignVCenter, title)
        p.setFont(_font(2.3))
        xs = _nice_step(self.x1 - self.x0)
        v = math.ceil(self.x0 / xs) * xs
        while v <= self.x1 + 1e-9:
            x = self.mx(v)
            p.setPen(_pen(GRID, 0.1, screen))
            p.drawLine(QPointF(x, inner.top()), QPointF(x, inner.bottom()))
            p.setPen(AXIS)
            label = xfmt(v) if xfmt else f"{round(v, 6):g}"
            p.drawText(QRectF(x - 12, inner.bottom() + 0.5, 24, 3.5), Qt.AlignHCenter | Qt.AlignTop, label)
            v += xs
        ys = _nice_step(self.y1 - self.y0, 4)
        v = math.ceil(self.y0 / ys) * ys
        while v <= self.y1 + 1e-9:
            y = self.my(v)
            p.setPen(_pen(GRID, 0.1, screen))
            p.drawLine(QPointF(inner.left(), y), QPointF(inner.right(), y))
            p.setPen(AXIS)
            p.drawText(QRectF(inner.left() - 11, y - 1.8, 10, 3.6), Qt.AlignRight | Qt.AlignVCenter,
                       f"{round(v, 6):g}")
            v += ys
        p.setPen(_pen(AXIS, 0.15, screen))
        p.setBrush(Qt.NoBrush)
        p.drawRect(inner)
        if xlabel:
            p.drawText(QRectF(inner.left(), inner.bottom() + 4, inner.width(), 3.5), Qt.AlignHCenter, xlabel)
        if ylabel:
            p.save()
            p.translate(rect.x() + 1.0, inner.center().y())
            p.rotate(-90)
            p.drawText(QRectF(-inner.height() / 2, 0, inner.height(), 3.5), Qt.AlignHCenter, ylabel)
            p.restore()
        p.restore()

    def mx(self, v: float) -> float:
        return self.r.left() + (v - self.x0) / (self.x1 - self.x0) * self.r.width()

    def my(self, v: float) -> float:
        return self.r.bottom() - (v - self.y0) / (self.y1 - self.y0) * self.r.height()

    def dot(self, x: float, y: float, color: QColor, radius: float = 0.6) -> None:
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QBrush(color))
        self.p.drawEllipse(QPointF(self.mx(x), self.my(y)), radius, radius)
        self.p.setBrush(Qt.NoBrush)


def no_data(p: QPainter, rect: QRectF, text: str) -> None:
    p.save()
    p.setPen(AXIS)
    p.setFont(_font(3))
    p.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, text)
    p.restore()


# --------------------------------------------------------------------------------- Mittelwertschlag


def paint_median_beat(p: QPainter, rect: QRectF, bs: BeatSet | None, screen: bool = True,
                      waves_ms: dict[str, float] | None = None,
                      others: list[tuple[np.ndarray, np.ndarray, str]] | None = None,
                      label: str = "") -> None:
    """Alle Schläge dünn grau (Extrasystolen orange), Median kräftig, auf EKG-Raster: 1 Kästchen = 40 ms × 0,1 mV.

    ``others``: weitere Medianschläge (t_ms, mV, Legende) zum Vergleich; ``label`` ist die Legende des eigenen.
    """
    p.save()
    p.fillRect(rect, QColor(255, 255, 255))
    t_ms = bs.t_ms if bs is not None else (others[0][0] if others else None)
    if t_ms is None or (bs is not None and bs.median is None and not others):
        no_data(p, rect, QCoreApplication.translate("Plots", "Too few normal beats for a median beat."))
        p.restore()
        return
    curves = [] if bs is None or bs.median is None else [bs.median]
    curves += [o[1] for o in others or []]
    if bs is not None and len(bs.beats):  # auch Extrasystolen sollen ganz zu sehen sein (ohne Ausreißer)
        curves += [np.percentile(bs.beats, 1, axis=0), np.percentile(bs.beats, 99, axis=0)]
    lo = min(-0.3, *(float(np.min(c)) - 0.15 for c in curves))
    hi = max(0.5, *(float(np.max(c)) + 0.15 for c in curves))
    # gleiche Kästchengröße in x und y: 40 ms ≙ 0,1 mV
    span_t = float(t_ms[-1] - t_ms[0])
    boxes_x, boxes_y = span_t / 40.0, (hi - lo) / 0.1
    box = min((rect.width() - 4) / boxes_x, (rect.height() - 10) / boxes_y)
    w, h = boxes_x * box, boxes_y * box
    origin = QPointF(rect.x() + (rect.width() - w) / 2, rect.y() + 2)
    grid = QRectF(origin.x(), origin.y(), w, h)
    p.setClipRect(rect)
    p.setRenderHint(QPainter.Antialiasing, False)  # feine Rasterlinien scharf (sonst verwischt und kaum sichtbar)
    t = math.ceil(t_ms[0] / 40.0) * 40.0  # senkrechte Linien auf Vielfachen von 40 ms (R-Zacke bei 0)
    while t <= t_ms[-1] + 1e-6:
        x = grid.left() + (t - t_ms[0]) / 40.0 * box
        major = round(t) % 200 == 0
        p.setPen(_pen(paper.GRID_MAJOR if major else paper.GRID_MINOR, 0.12 if major else 0.05, screen))
        p.drawLine(QPointF(x, grid.top()), QPointF(x, grid.bottom()))
        t += 40.0
    first_y = math.floor(hi / 0.1)
    for j in range(int(boxes_y) + 2):
        v = (first_y - j) * 0.1
        y = grid.top() + (hi - v) / 0.1 * box
        if y > grid.bottom() + 1e-6:
            break
        major = round(v * 10) % 5 == 0
        p.setPen(_pen(paper.GRID_MAJOR if major else paper.GRID_MINOR, 0.12 if major else 0.05, screen))
        p.drawLine(QPointF(grid.left(), y), QPointF(grid.right(), y))

    p.setRenderHint(QPainter.Antialiasing, True)

    def mx(t):
        return grid.left() + (t - t_ms[0]) / 40.0 * box

    def my(v):
        return grid.top() + (hi - v) / 0.1 * box

    def curve(t, v, pen):
        path = QPainterPath(QPointF(mx(t[0]), my(v[0])))
        for a, b in zip(t[1:], v[1:]):
            path.lineTo(mx(a), my(b))
        p.setPen(pen)
        p.drawPath(path)

    if bs is not None and len(bs.beats):
        step = max(1, len(bs.beats) // 120)  # bei 5 min nicht jeden Schlag zeichnen
        for i in range(0, len(bs.beats), step):
            curve(bs.t_ms, bs.beats[i], _pen(QColor(PREMATURE.red(), PREMATURE.green(), PREMATURE.blue(), 160)
                                            if bs.premature[i] else FAINT, 0.08, screen))
    legend = []
    if bs is not None and bs.median is not None:
        curve(bs.t_ms, bs.median, _pen(COMPARE[0], 0.35, screen))
        legend.append((COMPARE[0], label))
    for k, (t, v, name) in enumerate(others or []):
        color = COMPARE[(k + 1) % len(COMPARE)]
        curve(t, v, _pen(color, 0.35, screen))
        legend.append((color, name))
    if waves_ms and bs is not None and bs.median is not None:
        p.setFont(_font(2.6, True))
        for key, ms in waves_ms.items():
            if key not in WAVE_MARKS or not t_ms[0] <= ms <= t_ms[-1]:
                continue
            v = float(np.interp(ms, bs.t_ms, bs.median))
            p.setPen(_pen(POINT, 0.2, screen))
            p.drawLine(QPointF(mx(ms), my(v) - 1.5), QPointF(mx(ms), my(v) + 1.5))
            if key.endswith("peaks"):
                p.drawText(QRectF(mx(ms) - 3, my(v) - 5.5, 6, 3.5), Qt.AlignCenter, WAVE_MARKS[key])
    p.setFont(_font(2.4))
    y = grid.bottom() + 1
    p.setPen(AXIS)
    p.drawText(QRectF(rect.left(), y, rect.width(), 3.5), Qt.AlignHCenter,
               QCoreApplication.translate("Plots", "1 small box = 40 ms × 0.1 mV · R peak at 0 ms"))
    x = grid.left()
    for color, name in legend:
        if not name:
            continue
        p.setPen(_pen(color, 0.4, screen))
        p.drawLine(QPointF(x, y + 5.5), QPointF(x + 5, y + 5.5))
        p.setPen(AXIS)
        p.drawText(QRectF(x + 6, y + 3.8, 70, 3.5), Qt.AlignLeft, name)
        x += 8 + p.fontMetrics().horizontalAdvance(name)
    p.restore()


# --------------------------------------------------------------------------------- Rhythmus


def paint_tachogram(p: QPainter, rect: QRectF, t_s: np.ndarray, rr_ms: np.ndarray, premature: np.ndarray,
                    screen: bool = True) -> None:
    """Herzfrequenz Schlag für Schlag über die Zeit; vorzeitige Schläge orange."""
    title = QCoreApplication.translate("Plots", "Tachogram – heart rate beat by beat")
    if len(rr_ms) < 2:
        no_data(p, rect, QCoreApplication.translate("Plots", "Too few beats."))
        return
    hr = 60000.0 / rr_ms
    lo, hi = max(0.0, math.floor((hr.min() - 10) / 10) * 10), math.ceil((hr.max() + 10) / 10) * 10
    ax = Axes(p, rect, 0.0, float(max(t_s.max(), 1.0)), lo, hi, screen, title,
              QCoreApplication.translate("Plots", "time (s)"), "/min")
    p.save()
    p.setClipRect(ax.r)
    path = QPainterPath(QPointF(ax.mx(t_s[0]), ax.my(hr[0])))
    for a, b in zip(t_s[1:], hr[1:]):
        path.lineTo(ax.mx(a), ax.my(b))
    p.setPen(_pen(POINT, 0.15, screen))
    p.drawPath(path)
    for a, b, pm in zip(t_s, hr, premature):
        ax.dot(a, b, PREMATURE if pm else POINT, 0.8 if pm else 0.5)
    p.restore()


def paint_poincare(p: QPainter, rect: QRectF, rr_ms: np.ndarray, premature: np.ndarray, screen: bool = True) -> None:
    """RRₙ gegen RRₙ₊₁: regelmäßiger Rhythmus = enge Wolke an der Diagonale, Vorhofflimmern = breite Wolke,
    Extrasystolen = getrennte Inseln."""
    title = QCoreApplication.translate("Plots", "Poincaré plot")
    if len(rr_ms) < 3:
        no_data(p, rect, QCoreApplication.translate("Plots", "Too few beats."))
        return
    lo = math.floor((rr_ms.min() - 50) / 100) * 100
    hi = math.ceil((rr_ms.max() + 50) / 100) * 100
    ax = Axes(p, rect, lo, hi, lo, hi, screen, title, "RRₙ (ms)", "RRₙ₊₁ (ms)", square=True)
    p.save()
    p.setClipRect(ax.r)
    p.setPen(_pen(GRID.darker(130), 0.12, screen))
    p.drawLine(QPointF(ax.mx(lo), ax.my(lo)), QPointF(ax.mx(hi), ax.my(hi)))
    for i in range(len(rr_ms) - 1):
        pm = bool(premature[i] or premature[i + 1])
        ax.dot(rr_ms[i], rr_ms[i + 1], PREMATURE if pm else POINT, 0.7 if pm else 0.5)
    p.restore()
    sd1, sd2 = poincare_sd(rr_ms)
    if sd1 is not None:
        p.save()
        p.setPen(AXIS)
        p.setFont(_font(2.4))
        p.drawText(QRectF(ax.r.left() + 1, ax.r.top() + 0.5, ax.r.width(), 3.5), Qt.AlignLeft,
                   f"SD1 {sd1:.0f} ms · SD2 {sd2:.0f} ms")
        p.restore()


def paint_rr_histogram(p: QPainter, rect: QRectF, rr_ms: np.ndarray, screen: bool = True) -> None:
    title = QCoreApplication.translate("Plots", "RR intervals")
    if len(rr_ms) < 2:
        no_data(p, rect, QCoreApplication.translate("Plots", "Too few beats."))
        return
    lo = math.floor((rr_ms.min() - 25) / 50) * 50
    hi = math.ceil((rr_ms.max() + 25) / 50) * 50
    counts, edges = np.histogram(rr_ms, bins=np.arange(lo, hi + 25, 25))
    ax = Axes(p, rect, lo, hi, 0, float(max(counts.max(), 1)) * 1.1, screen, title, "RR (ms)",
              QCoreApplication.translate("Plots", "beats"))
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(POINT.lighter(140)))
    for c, a, b in zip(counts, edges[:-1], edges[1:]):
        if c:
            p.drawRect(QRectF(QPointF(ax.mx(a) + 0.15, ax.my(c)), QPointF(ax.mx(b) - 0.15, ax.my(0))))
    p.restore()


def paint_rhythm(p: QPainter, rect: QRectF, t_s, rr_ms, premature_rr, screen: bool = True) -> None:
    """Tachogramm, Poincaré und Histogramm nebeneinander (Reihenfolge wie im Programm)."""
    h = rect.height()
    w_poin = min(h, rect.width() * 0.3)
    w_hist = rect.width() * 0.22
    w_tach = rect.width() - w_poin - w_hist - 4
    x = rect.x()
    paint_tachogram(p, QRectF(x, rect.y(), w_tach, h), t_s, rr_ms, premature_rr, screen)
    x += w_tach + 2
    paint_poincare(p, QRectF(x, rect.y(), w_poin, h), rr_ms, premature_rr, screen)
    x += w_poin + 2
    paint_rr_histogram(p, QRectF(x, rect.y(), w_hist, h), rr_ms, screen)


# --------------------------------------------------------------------------------- Verlauf


def paint_trend(p: QPainter, rect: QRectF, times: list[dt.datetime], values: list[float | None], title: str,
                unit: str, alert: list[bool], symptom: list[bool], screen: bool = True,
                selected: int | None = None) -> list[tuple[int, QPointF]]:
    """Werte über die Zeit (Datum); rot = Rhythmus-Hinweis oder Gerätebefund, Ring = Notiz/Symptom.

    Gibt (Index, Punkt in mm) der gezeichneten Werte zurück (für Mausklicks).
    """
    pts = [(i, t, v) for i, (t, v) in enumerate(zip(times, values)) if v is not None]
    if not pts:
        no_data(p, rect, f"{title}: " + QCoreApplication.translate("Plots", "no values"))
        return []
    t0 = min(t for _, t, _ in pts)
    xs = [(t - t0).total_seconds() / 86400 for _, t, _ in pts]
    vs = [v for _, _, v in pts]
    span = max(vs) - min(vs)
    pad = span * 0.15 if span > 1e-9 else max(abs(vs[0]) * 0.5, 0.1)  # gleiche Werte: Band um den Wert
    x1 = max(max(xs), 1.0)
    ax = Axes(p, rect, 0.0, x1 * 1.02, min(vs) - pad, max(vs) + pad, screen, f"{title} ({unit})",
              xfmt=lambda d: (t0 + dt.timedelta(days=d)).strftime("%m-%d"))
    out = []
    p.save()
    p.setClipRect(ax.r.adjusted(-1, -1, 1, 1))
    if len(pts) > 1:
        path = QPainterPath(QPointF(ax.mx(xs[0]), ax.my(vs[0])))
        for x, v in zip(xs[1:], vs[1:]):
            path.lineTo(ax.mx(x), ax.my(v))
        p.setPen(_pen(GRID.darker(140), 0.12, screen))
        p.drawPath(path)
    for (i, _, v), x in zip(pts, xs):
        ax.dot(x, v, ALERT if alert[i] else POINT, 0.8)
        pt = QPointF(ax.mx(x), ax.my(v))
        if symptom[i]:
            p.setPen(_pen(ALERT.darker(120), 0.18, screen))
            p.drawEllipse(pt, 1.6, 1.6)
        if selected == i:
            p.setPen(_pen(QColor(0, 0, 0), 0.25, screen))
            p.drawRect(QRectF(pt.x() - 2, pt.y() - 2, 4, 4))
        out.append((i, pt))
    p.restore()
    return out
