"""Eigene Engine „Checkmate Basic“: R-Zacken (Pan-Tompkins-artig), Signalqualität, RR/HRV, Rhythmus-Hinweise.

Nur numpy/scipy. Alle Filter nullphasig; die Rohdaten bleiben unverändert.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage, signal

from .base import AnalysisInput, AnalysisResult, Quality
from .rr import RhythmParams, metrics_and_hints

VERSION = "1.0.0"


def _bandpass(x: np.ndarray, fs: float, lo: float, hi: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, [lo, min(hi, 0.45 * fs)], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


def qrs_polarity(clean: np.ndarray, beats: np.ndarray, fs: float) -> float:
    """+1 oder −1: überwiegt im QRS (±75 ms) die positive oder die negative Auslenkung?"""
    w = int(0.075 * fs)
    seg = [clean[max(0, c - w): c + w] for c in beats]
    seg = [s for s in seg if len(s)]
    if not seg:
        return 1.0
    pos = np.median([s.max() for s in seg])
    neg = -np.median([s.min() for s in seg])
    return 1.0 if pos >= neg else -1.0


def detect_r_peaks(mv: np.ndarray, fs: float) -> tuple[np.ndarray, dict]:
    """R-Zacken als Sample-Indizes. Gibt zusätzlich Zwischengrößen für die Qualitätsprüfung zurück."""
    x = np.asarray(mv, dtype=float)
    x = x - np.median(x)
    clean = _bandpass(x, fs, 0.5, 40.0)
    bp = _bandpass(x, fs, 5.0, 15.0)
    energy = np.gradient(bp) ** 2
    mwi = ndimage.uniform_filter1d(energy, max(1, int(round(0.15 * fs))), mode="nearest")
    # Lokale Hüllkurve (2-s-Maximum, über 8 s geglättet) → adaptive Schwelle trotz Amplitudenschwankungen
    env = ndimage.maximum_filter1d(mwi, int(2 * fs), mode="nearest")
    env = ndimage.median_filter(env, int(8 * fs) | 1, mode="nearest")
    thr = 0.22 * env  # 0,22: auf MIT-BIH bester Kompromiss Se/PPV (tools/validate_engines.py)
    peaks, _ = signal.find_peaks(mwi, distance=int(0.2 * fs))
    cand = peaks[mwi[peaks] > thr[peaks]]
    # Suche nach verpassten Schlägen in langen Lücken mit halber Schwelle
    if len(cand) > 3:
        rr = np.diff(cand)
        med = np.median(rr)
        extra = []
        for a, b in zip(cand[:-1], cand[1:]):
            if b - a > 1.66 * med:
                inner = peaks[(peaks > a + 0.2 * fs) & (peaks < b - 0.2 * fs)]
                inner = inner[mwi[inner] > 0.5 * thr[inner]]
                if len(inner):
                    extra.append(inner[np.argmax(mwi[inner])])
        cand = np.sort(np.concatenate([cand, np.asarray(extra, dtype=int)]))
    w = int(0.075 * fs)
    polarity = qrs_polarity(clean, cand, fs)
    r = np.array([max(0, c - w) + int(np.argmax(polarity * clean[max(0, c - w): c + w])) for c in cand], dtype=int)
    if len(r):
        r = np.unique(r)
        keep = np.concatenate([[True], np.diff(r) >= int(0.2 * fs)])
        r = r[keep]
    return r, {"clean": clean, "polarity": polarity}


def assess_quality(mv: np.ndarray, fs: float, beats: np.ndarray, clean: np.ndarray, polarity: float,
                   rp: RhythmParams) -> Quality:
    reasons: list[str] = []
    x = np.asarray(mv, dtype=float)
    if np.std(clean) < 0.02:
        reasons.append("flat_line")
    # Übersteuerung: Plateaus am Minimum/Maximum
    elif len(x) and (np.mean(x == x.max()) > 0.01 or np.mean(x == x.min()) > 0.01):
        reasons.append("clipping")
    score = None
    if len(beats) < 5:
        reasons.append("too_few_beats")
    else:
        rr = np.diff(beats) / fs * 1000
        if np.mean((rr < rp.rr_min_ms) | (rr > rp.rr_max_ms)) > 0.2:
            reasons.append("implausible_rr")
        # Schlag-Vorlage: mittlere Korrelation aller Schläge mit dem Median-Schlag (−100…+150 ms)
        a, b = int(0.1 * fs), int(0.15 * fs)
        segs = np.array([clean[i - a: i + b] for i in beats if i - a >= 0 and i + b <= len(clean)])
        if len(segs) >= 3:
            tmpl = np.median(segs, axis=0)
            corr = [np.corrcoef(s, tmpl)[0, 1] for s in segs if np.std(s) > 0]
            score = float(np.clip(np.mean(corr), 0, 1)) if corr else 0.0
            if score < 0.7:
                reasons.append("inconsistent_beats")
            # Hochfrequentes Rauschen im Verhältnis zur R-Amplitude
            hf = x - _lowpass(x, fs, 40.0)
            r_amp = np.median(np.abs(polarity * clean[beats]))
            if r_amp > 0 and np.std(hf) / r_amp > 0.15:
                reasons.append("noisy")
    return Quality(ok=not reasons, reasons=reasons, score=round(score, 3) if score is not None else None)


def _lowpass(x: np.ndarray, fs: float, hz: float) -> np.ndarray:
    if hz >= 0.45 * fs:
        return x
    sos = signal.butter(4, hz, btype="lowpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


class BasicEngine:
    key = "checkmate-basic"
    name = "Checkmate Basic"
    version = VERSION
    third_party = False
    license = "GPL-3.0-or-later"
    copyright = ""
    url = ""
    citation = ""

    def __init__(self, rhythm: RhythmParams | None = None):
        self.rhythm = rhythm or RhythmParams()

    def available(self) -> tuple[bool, str]:
        return True, ""

    def params(self) -> dict:
        return {"detector": "bandpass 5-15 Hz, derivative, squaring, 150 ms window, adaptive threshold 0.22, "
                            "search-back 1.66 x RR, refractory 200 ms",
                "display_filter": "bandpass 0.5-40 Hz (zero-phase)", "rhythm": self.rhythm.to_dict()}

    def analyze(self, inp: AnalysisInput) -> AnalysisResult:
        beats, aux = detect_r_peaks(inp.mv, inp.fs)
        q = assess_quality(inp.mv, inp.fs, beats, aux["clean"], aux["polarity"], self.rhythm)
        metrics, hints = metrics_and_hints(beats, inp.fs, inp.duration_s, q.ok, self.rhythm)
        metrics["polarity"] = int(aux["polarity"])
        return AnalysisResult(engine=self.key, engine_name=self.name, engine_version=self.version,
                              params=self.params(), quality=q, beats=[int(b) for b in beats], metrics=metrics,
                              hints=hints)
