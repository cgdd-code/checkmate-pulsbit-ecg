"""RR-Kennzahlen und Rhythmus-Hinweise aus R-Zacken. Von allen Engines gemeinsam nutzbar (gleiche Regeln, vergleichbar).

Schwellen sind Parameter und gehen in ``params`` jedes Ergebnisses ein (versioniert).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy import interpolate, signal

from .base import Hint


@dataclass(frozen=True)
class RhythmParams:
    rr_min_ms: float = 250.0  # plausibler Bereich einzelner RR-Intervalle
    rr_max_ms: float = 2000.0
    brady_bpm: float = 50.0
    tachy_bpm: float = 100.0
    # Vorhofflimmern-Hinweis, angelehnt an Dash et al. 2009 (Ann Biomed Eng 37:1701): normierter RMSSD, Turning-Point-
    # Ratio und Sample-Entropie auf den RR-Intervallen, Ausreißer (Extrasystolen) vorher abgeschnitten.
    af_min_beats: int = 12
    af_nrmssd: float = 0.10
    af_sampen: float = 0.80
    af_tpr_low: float = 0.54
    af_tpr_high: float = 0.77
    # Extrasystole: RR < 80 % des lokalen Medians, gefolgt von RR > 110 % (kompensatorische Pause)
    premature_ratio: float = 0.80
    compensatory_ratio: float = 1.10
    freq_min_s: float = 120.0  # Frequenzbereich der HRV erst ab dieser Länge

    def to_dict(self) -> dict:
        return asdict(self)


def premature_indices(rr_ms: np.ndarray, p: RhythmParams | None = None) -> list[int]:
    """Indizes (in der Schlagliste) vorzeitiger Schläge: RR < ``premature_ratio`` × lokaler Median, gefolgt von einer
    kompensatorischen Pause (RR > ``compensatory_ratio`` × lokaler Median)."""
    p = p or RhythmParams()
    rr = np.asarray(rr_ms, dtype=float)
    out = []
    for i in range(1, len(rr) - 1):
        lo, hi = max(0, i - 3), min(len(rr), i + 4)
        local = np.median(np.delete(rr[lo:hi], i - lo))
        if rr[i] < p.premature_ratio * local and rr[i + 1] > p.compensatory_ratio * local:
            out.append(i + 1)  # Index des vorzeitigen Schlags
    return out


def _sampen(x: np.ndarray, m: int = 2, r: float = 0.2) -> float | None:
    """Sample-Entropie (Richman & Moorman 2000), Toleranz r × Standardabweichung."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < m + 3:
        return None
    tol = r * np.std(x)
    if tol == 0:
        return 0.0

    def count(mm: int) -> int:
        emb = np.lib.stride_tricks.sliding_window_view(x, mm)[: n - m]
        d = np.max(np.abs(emb[:, None, :] - emb[None, :, :]), axis=2)
        return int((np.sum(d <= tol) - len(emb)) // 2)

    b, a = count(m), count(m + 1)
    if a == 0 or b == 0:
        return None
    return float(-np.log(a / b))


def _tpr(x: np.ndarray) -> float | None:
    """Turning-Point-Ratio: Anteil lokaler Extrema; Zufallsfolge ≈ 2/3."""
    if len(x) < 3:
        return None
    mid, prev, nxt = x[1:-1], x[:-2], x[2:]
    tp = np.sum(((mid > prev) & (mid > nxt)) | ((mid < prev) & (mid < nxt)))
    return float(tp / (len(x) - 2))


def _freq_domain(beats_s: np.ndarray, rr_ms: np.ndarray) -> dict[str, float]:
    """LF (0,04–0,15 Hz), HF (0,15–0,4 Hz) aus 4-Hz-interpolierter RR-Serie, Welch."""
    t = beats_s[1:]
    fs = 4.0
    grid = np.arange(t[0], t[-1], 1 / fs)
    if len(grid) < 64:
        return {}
    rr_i = interpolate.interp1d(t, rr_ms, kind="cubic" if len(t) > 3 else "linear")(grid)
    f, p = signal.welch(rr_i - rr_i.mean(), fs=fs, nperseg=min(256, len(grid)))
    lf = float(np.trapezoid(p[(f >= 0.04) & (f < 0.15)], f[(f >= 0.04) & (f < 0.15)]))
    hf = float(np.trapezoid(p[(f >= 0.15) & (f < 0.40)], f[(f >= 0.15) & (f < 0.40)]))
    return {"lf_ms2": lf, "hf_ms2": hf, "lf_hf": lf / hf if hf > 0 else None}


def metrics_and_hints(beats: np.ndarray, fs: float, duration_s: float, rhythm_ok: bool,
                      p: RhythmParams = RhythmParams()) -> tuple[dict, list[Hint]]:
    """Kennzahlen aus R-Zacken (Sample-Indizes); Hinweise nur, wenn ``rhythm_ok`` (Signalqualität ausreichend)."""
    beats = np.asarray(beats, dtype=float)
    m: dict = {"n_beats": int(len(beats)), "analyzed_s": round(duration_s, 3)}
    hints: list[Hint] = []
    if len(beats) < 3:
        return m, hints
    bs = beats / fs
    rr = np.diff(bs) * 1000.0
    valid = (rr >= p.rr_min_ms) & (rr <= p.rr_max_ms)
    m["rr_invalid"] = int(np.sum(~valid))
    rrv = rr[valid]
    if len(rrv) < 2:
        return m, hints
    mean_rr = float(np.mean(rrv))
    d = np.diff(rrv)
    m.update({
        "hr_bpm": round(60000.0 / mean_rr, 1),
        "rr_mean_ms": round(mean_rr, 1),
        "rr_min_ms": round(float(np.min(rrv)), 1),
        "rr_max_ms": round(float(np.max(rrv)), 1),
        "sdnn_ms": round(float(np.std(rrv, ddof=1)), 1),
        "rmssd_ms": round(float(np.sqrt(np.mean(d**2))), 1) if len(d) else None,
        "pnn50_pct": round(float(np.mean(np.abs(d) > 50) * 100), 1) if len(d) else None,
        "sd1_ms": round(float(np.std(d, ddof=1) / np.sqrt(2)), 1) if len(d) > 1 else None,
    })
    if duration_s >= p.freq_min_s and np.all(valid):
        m.update({k: (round(v, 3) if v is not None else None) for k, v in _freq_domain(bs, rr).items()})

    # Extrasystolen (vorzeitig + kompensatorische Pause)
    premature = premature_indices(rr, p)
    m["premature_beats"] = len(premature)

    # Vorhofflimmern-Merkmale ohne Extrasystolen: das vorzeitige Intervall und die Pause danach entfernen
    drop = {j for i in premature for j in (i - 1, i)}
    keep = np.array([j for j in range(len(rr)) if j not in drop and valid[j]], dtype=int)
    rr_af = rr[keep] if len(keep) else rrv
    nrmssd = float(np.sqrt(np.mean(np.diff(rr_af) ** 2)) / np.mean(rr_af)) if len(rr_af) > 2 else None
    tpr = _tpr(rr_af)
    sampen = _sampen(rr_af)
    m.update({"nrmssd": round(nrmssd, 4) if nrmssd is not None else None,
              "tpr": round(tpr, 3) if tpr is not None else None,
              "sampen": round(sampen, 3) if sampen is not None else None})

    if not rhythm_ok:
        return m, hints
    hr = m["hr_bpm"]
    af_votes = None
    if len(rr_af) + 1 >= p.af_min_beats and nrmssd is not None:
        crit = [nrmssd > p.af_nrmssd,
                sampen is not None and sampen > p.af_sampen,
                tpr is not None and p.af_tpr_low <= tpr <= p.af_tpr_high]
        af_votes = sum(crit)
        if crit[0] and af_votes >= 2:
            hints.append(Hint("irregular_rhythm_af_suspected", confidence=round(af_votes / 3, 2),
                              start_s=round(float(bs[0]), 2), end_s=round(float(bs[-1]), 2),
                              detail={"nrmssd": m["nrmssd"], "sampen": m["sampen"], "tpr": m["tpr"]}))
    af = any(h.code == "irregular_rhythm_af_suspected" for h in hints)
    if hr < p.brady_bpm:
        hints.append(Hint("bradycardia", detail={"hr_bpm": hr}))
    elif hr > p.tachy_bpm:
        hints.append(Hint("tachycardia", detail={"hr_bpm": hr}))
    if premature and not af:
        hints.append(Hint("premature_beats", detail={"count": len(premature),
                                                     "at_s": [round(float(bs[i]), 2) for i in premature]}))
    if not hints:
        hints.append(Hint("no_rhythm_abnormality_detected"))
    return m, hints
