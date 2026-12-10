"""Schlagfenster, Mittelwertschlag und RR-Folgen für die Darstellung (Mittelwertschlag, Tachogramm, Poincaré).

Arbeitet auf den R-Zacken einer Analyse-Engine; das Signal selbst bleibt unverändert. Vorzeitige Schläge werden mit
derselben Regel erkannt wie in der Analyse (``analysis.rr.premature_indices``) und nicht in den Median genommen.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..analysis.rr import RhythmParams, premature_indices


@dataclass
class BeatSet:
    t_ms: np.ndarray  # Zeitachse relativ zur R-Zacke
    beats: np.ndarray  # (n, len(t_ms)) mV, je Schlag auf die eigene Grundlinie (PR-Strecke) bezogen
    premature: np.ndarray  # bool je Zeile
    median: np.ndarray | None  # Median der normalen Schläge (oder None)


def rr_series(beats, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """(Zeitpunkt s des zweiten Schlags, RR ms) je Intervall."""
    b = np.asarray(beats, dtype=float)
    if len(b) < 2:
        return np.array([]), np.array([])
    return b[1:] / fs, np.diff(b) / fs * 1000.0


def premature_mask(beats, fs: float, params: RhythmParams | None = None) -> np.ndarray:
    """bool je Schlag: vorzeitig (Extrasystole) nach der Regel der Analyse."""
    _, rr = rr_series(beats, fs)
    mask = np.zeros(len(beats), dtype=bool)
    for i in premature_indices(rr, params):
        mask[i] = True
    return mask


def beat_matrix(mv, fs: float, beats, pre_s: float = 0.25, post_s: float = 0.45,
                params: RhythmParams | None = None) -> BeatSet:
    """Schneidet je Schlag ein Fenster [R − pre, R + post] aus; Schläge am Rand fallen weg.

    Grundlinie je Schlag: Median der PR-Strecke 90 … 50 ms vor der R-Zacke (zwischen P-Welle und QRS), damit auch
    vorzeitige Schläge, deren Fenster in der vorigen T-Welle beginnt, richtig liegen.
    """
    mv = np.asarray(mv, dtype=float)
    b = np.asarray(beats, dtype=int)
    pre, post = int(round(pre_s * fs)), int(round(post_s * fs))
    t_ms = np.arange(-pre, post + 1) / fs * 1000.0
    prem_all = premature_mask(b, fs, params) if len(b) else np.zeros(0, dtype=bool)
    rows, prem = [], []
    b0, b1 = pre - int(round(0.09 * fs)), pre - int(round(0.05 * fs))
    for i, r in enumerate(b):
        if r - pre < 0 or r + post >= len(mv):
            continue
        seg = mv[r - pre: r + post + 1]
        rows.append(seg - float(np.median(seg[max(0, b0): max(b0 + 1, b1)])))
        prem.append(bool(prem_all[i]))
    beats_m = np.array(rows) if rows else np.zeros((0, len(t_ms)))
    prem_a = np.array(prem, dtype=bool)
    normal = beats_m[~prem_a] if len(beats_m) else beats_m
    median = np.median(normal, axis=0) if len(normal) >= 3 else None
    return BeatSet(t_ms, beats_m, prem_a, median)


def poincare_sd(rr_ms) -> tuple[float | None, float | None]:
    """SD1 (kurzfristige) und SD2 (langfristige Streuung) des Poincaré-Diagramms in ms."""
    rr = np.asarray(rr_ms, dtype=float)
    if len(rr) < 3:
        return None, None
    x, y = rr[:-1], rr[1:]
    sd1 = float(np.std((y - x) / np.sqrt(2), ddof=1))
    sd2 = float(np.std((y + x) / np.sqrt(2), ddof=1))
    return sd1, sd2


def wave_offsets_ms(waves: dict, beats, fs: float, max_ms: float = 600.0) -> dict[str, float]:
    """Typische Lage der Wellenpunkte (z. B. ``p_peaks``, ``t_offsets``) relativ zur R-Zacke in ms (Median)."""
    b = np.sort(np.asarray(beats, dtype=float))
    out: dict[str, float] = {}
    if len(b) == 0:
        return out
    for key, idx in (waves or {}).items():
        w = np.array([i for i in idx if i is not None], dtype=float)
        if len(w) == 0:
            continue
        pos = np.clip(np.searchsorted(b, w), 1, len(b) - 1)
        nearest = np.where(np.abs(w - b[pos - 1]) <= np.abs(w - b[pos]), b[pos - 1], b[pos])
        off = (w - nearest) / fs * 1000.0
        off = off[np.abs(off) <= max_ms]
        if len(off):
            out[key] = float(np.median(off))
    return out
