"""EKG auf Millimeterpapier: gemeinsame Zeichenroutine für Bildschirm und PDF-Bericht (docs/07 R-REP-1).

Koordinaten in Millimetern: Der Aufrufer skaliert den QPainter so, dass 1 Einheit = 1 mm ist.
Standard: 25 mm/s, 10 mm/mV, Zeilen à 10 s, Raster 1 mm / 5 mm, Eichzacke 1 mV.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

SPEED_MM_S = 25.0
GAIN_MM_MV = 10.0
ROW_SECONDS = 10.0
ROW_HEIGHT_MM = 30.0
LEFT_MM = 10.0  # Rand für Eichzacke

GRID_MINOR = QColor(250, 200, 200)
GRID_MAJOR = QColor(235, 135, 135)
TRACE = QColor(0, 0, 0)
LABEL = QColor(120, 40, 40)
BEAT = QColor(20, 90, 200)  # Markierung der R-Zacken (automatische Analyse)


def row_count(n_samples: int, fs: float, row_seconds: float = ROW_SECONDS) -> int:
    """n Samples überspannen (n − 1) / fs Sekunden: 7501 Samples = 30,0 s = 3 Zeilen à 10 s."""
    return max(1, math.ceil(round((n_samples - 1) / fs, 6) / row_seconds))


def strip_size_mm(n_samples: int, fs: float, row_seconds: float = ROW_SECONDS,
                  row_height_mm: float = ROW_HEIGHT_MM, rows: int | None = None) -> tuple[float, float]:
    rows = row_count(n_samples, fs, row_seconds) if rows is None else rows
    return LEFT_MM + row_seconds * SPEED_MM_S, rows * row_height_mm


def _pen(color: QColor, width_mm: float, screen: bool) -> QPen:
    pen = QPen(color)
    if screen:
        pen.setCosmetic(True)
        pen.setWidthF(max(1.0, width_mm * 10))  # Bildschirm: ganze Pixel
    else:
        pen.setWidthF(width_mm)
    return pen


def paint_grid(p: QPainter, rect: QRectF, screen: bool = True) -> None:
    p.save()
    minor = _pen(GRID_MINOR, 0.05, screen)
    major = _pen(GRID_MAJOR, 0.12, screen)
    x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    for pen, step in ((minor, 1.0), (major, 5.0)):
        p.setPen(pen)
        if screen and step == 1.0 and p.transform().m11() < 2.5:
            continue  # zu klein: nur 5-mm-Raster
        i = 0
        while i * step <= w + 1e-6:
            x = x0 + i * step
            p.drawLine(QPointF(x, y0), QPointF(x, y0 + h))
            i += 1
        i = 0
        while i * step <= h + 1e-6:
            y = y0 + i * step
            p.drawLine(QPointF(x0, y), QPointF(x0 + w, y))
            i += 1
    p.restore()


def paint_strips(
    p: QPainter,
    origin: QPointF,
    mv: np.ndarray,
    fs: float,
    row_seconds: float = ROW_SECONDS,
    row_height_mm: float = ROW_HEIGHT_MM,
    first_row: int = 0,
    rows: int | None = None,
    screen: bool = True,
    row_label=lambda t0, t1: f"{t0:g}–{t1:g} s",
    beats: np.ndarray | None = None,
) -> int:
    """Zeichnet die Zeilen ``first_row`` … ``first_row + rows − 1`` ab ``origin`` (mm). Gibt die Zeilenzahl zurück.

    ``beats``: optionale R-Zacken (Sample-Indizes) als kleine Dreiecke am oberen Zeilenrand.
    """
    total_rows = row_count(len(mv), fs, row_seconds)
    rows = total_rows - first_row if rows is None else min(rows, total_rows - first_row)
    width_mm, _ = strip_size_mm(len(mv), fs, row_seconds, row_height_mm)
    paper = QRectF(origin.x(), origin.y(), width_mm, rows * row_height_mm)
    p.fillRect(paper, QColor(255, 255, 255))
    paint_grid(p, paper, screen)
    if len(mv) == 0:
        return 0
    offset = float(np.median(mv))  # nur zur senkrechten Lage, das Signal selbst bleibt unverändert
    per_row = int(round(fs * row_seconds))
    font = QFont()
    font.setPixelSize(3)
    p.save()
    p.setClipRect(paper)
    for k in range(rows):
        r = first_row + k
        top = origin.y() + k * row_height_mm
        base = top + row_height_mm * 0.6
        x0 = origin.x() + LEFT_MM
        # Eichzacke 1 mV, 0,2 s breit
        p.setPen(_pen(TRACE, 0.2, screen))
        cal = QPainterPath(QPointF(origin.x() + 2, base))
        cal.lineTo(origin.x() + 3, base)
        cal.lineTo(origin.x() + 3, base - GAIN_MM_MV)
        cal.lineTo(origin.x() + 8, base - GAIN_MM_MV)
        cal.lineTo(origin.x() + 8, base)
        cal.lineTo(origin.x() + 9, base)
        p.drawPath(cal)
        seg = mv[r * per_row : (r + 1) * per_row + 1]
        if len(seg):
            xs = x0 + np.arange(len(seg)) / fs * SPEED_MM_S
            ys = base - (seg - offset) * GAIN_MM_MV
            path = QPainterPath(QPointF(xs[0], ys[0]))
            for x, y in zip(xs[1:], ys[1:]):
                path.lineTo(x, y)
            p.setPen(_pen(TRACE, 0.25, screen))
            p.drawPath(path)
        if beats is not None and len(beats):
            lo, hi = r * per_row, (r + 1) * per_row
            p.setPen(Qt.NoPen)
            p.setBrush(BEAT)
            for b in beats[(beats >= lo) & (beats <= hi)]:
                x = x0 + (b - lo) / fs * SPEED_MM_S
                tri = QPainterPath(QPointF(x, top + 5.0))
                tri.lineTo(x - 0.8, top + 3.6)
                tri.lineTo(x + 0.8, top + 3.6)
                tri.closeSubpath()
                p.drawPath(tri)
            p.setBrush(Qt.NoBrush)
        p.setPen(LABEL)
        p.setFont(font)
        t0 = r * row_seconds
        t1 = min((r + 1) * row_seconds, (len(mv) - 1) / fs)
        p.drawText(QRectF(x0 + 1, top + 0.5, 60, 4), Qt.AlignLeft | Qt.AlignTop, row_label(t0, round(t1, 1)))
    p.restore()
    return rows
