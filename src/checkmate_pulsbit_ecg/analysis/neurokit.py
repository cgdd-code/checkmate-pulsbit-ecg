"""Engine „NeuroKit2“ (optional, ``uv sync --extra analysis``): R-Zacken, Signalqualität, P/QRS/T-Abgrenzung.

Die Rhythmus-Hinweise nutzen dieselben Regeln wie die eigene Engine (``rr.py``), damit Unterschiede nur aus der
Schlagerkennung kommen. Die Intervalle (QRS, QT, PR) sind bei Handelektroden unsicher: Vergleichswerte zum Gerät.

Abgrenzung (Adapter 2): Verfahren „prominence“ statt „dwt“. „dwt“ setzte bei 250 Hz den QRS-Beginn oft in die P-Welle
(QTDB, 103 Aufnahmen: QRS im Mittel +82 ms zu breit). Jede Schlaggrenze wird auf Plausibilität geprüft; streuen die
QRS-Breiten zu stark oder sind zu wenige Schläge plausibel, gibt die Engine QRS/QT/PR gar nicht aus (``None``) statt
einer falschen Zahl. Prüfung: ``tools/validate_engines.py --db qtdb``.
"""

from __future__ import annotations

import warnings

import numpy as np

from .base import AnalysisInput, AnalysisResult, Quality
from .builtin import assess_quality, qrs_polarity
from .rr import RhythmParams, metrics_and_hints

ADAPTER_VERSION = "2"  # Version dieses Adapters; die Engine-Version enthält zusätzlich die NeuroKit2-Version

_WAVE_KEYS = ("ECG_P_Onsets", "ECG_P_Peaks", "ECG_P_Offsets", "ECG_Q_Peaks", "ECG_R_Onsets", "ECG_R_Offsets",
              "ECG_S_Peaks", "ECG_T_Onsets", "ECG_T_Peaks", "ECG_T_Offsets")


def _nk():
    import neurokit2 as nk

    return nk


def _ints(values) -> list[int | None]:
    return [None if v is None or (isinstance(v, float) and np.isnan(v)) else int(v) for v in values]


# Plausibilität je Schlag (ms) und für die ganze Aufnahme
QRS_MS = (40.0, 200.0)  # QRS-Breite
R_SIDE_MS = 120.0  # QRS-Beginn bzw. -Ende höchstens so weit von der R-Zacke entfernt
QT_MS = (200.0, 650.0)
PR_MS = (60.0, 350.0)
MIN_VALID_SHARE = 0.5  # mindestens so viele Schläge mit plausibler QRS-Abgrenzung
MAX_QRS_IQR_MS = 40.0  # größere Streuung der QRS-Breite = Abgrenzung unzuverlässig


def _arr(waves: dict, key: str, n: int) -> np.ndarray:
    v = [np.nan if x is None else float(x) for x in waves.get(key, [])][:n]
    return np.array(v + [np.nan] * (n - len(v)))


def intervals(waves: dict, beats, fs: float) -> tuple[dict, dict]:
    """QRS/QT/PR (Median der plausiblen Schläge) und bereinigte Wellenpunkte.

    Unplausible Grenzen (R-Beginn vor P-Ende oder weit von der R-Zacke, Breite außerhalb der Grenzen) werden je Schlag
    verworfen und in den gespeicherten Wellenpunkten auf ``None`` gesetzt. Sind weniger als die Hälfte der Schläge
    plausibel oder streuen die QRS-Breiten zu stark, sind alle drei Intervalle ``None``.
    """
    b = np.asarray(beats, dtype=float)
    n = len(b)
    ms = 1000.0 / fs
    on, off = _arr(waves, "r_onsets", n), _arr(waves, "r_offsets", n)
    p_on, p_off, t_off = _arr(waves, "p_onsets", n), _arr(waves, "p_offsets", n), _arr(waves, "t_offsets", n)
    with np.errstate(invalid="ignore"):
        qrs = (off - on) * ms
        ok = ((on < b) & (off > b) & ((b - on) * ms <= R_SIDE_MS) & ((off - b) * ms <= R_SIDE_MS)
              & (qrs >= QRS_MS[0]) & (qrs <= QRS_MS[1]) & ~(p_off > on))
        qt = (t_off - on) * ms
        ok_qt = ok & (t_off > off) & (qt >= QT_MS[0]) & (qt <= QT_MS[1])
        pr = (on - p_on) * ms
        ok_pr = ok & (p_on < on) & (pr >= PR_MS[0]) & (pr <= PR_MS[1])
    valid = int(ok.sum())
    out = {"qrs_ms": None, "qt_ms": None, "pr_ms": None,
           "intervals_valid_pct": round(100 * valid / n, 1) if n else None}
    if n and valid >= max(3, MIN_VALID_SHARE * n):
        q25, q75 = np.percentile(qrs[ok], [25, 75])
        if q75 - q25 <= MAX_QRS_IQR_MS:
            out["qrs_ms"] = round(float(np.median(qrs[ok])), 1)
            if ok_qt.sum() >= 3:
                out["qt_ms"] = round(float(np.median(qt[ok_qt])), 1)
            if ok_pr.sum() >= 3:
                out["pr_ms"] = round(float(np.median(pr[ok_pr])), 1)
    cleaned = dict(waves)
    for key in ("r_onsets", "r_offsets"):  # unplausible QRS-Grenzen nicht anzeigen
        if key in cleaned:
            cleaned[key] = [v if i < n and ok[i] else None for i, v in enumerate(cleaned[key])]
    return out, cleaned


class NeuroKitEngine:
    key = "neurokit2"
    name = "NeuroKit2"
    third_party = True
    license = "MIT"
    copyright = "© 2020 Dominique Makowski and contributors"
    url = "https://github.com/neuropsychology/NeuroKit"
    citation = ("Makowski, D., Pham, T., Lau, Z. J., Brammer, J. C., Lespinasse, F., Pham, H., Schölzel, C., & "
                "Chen, S. H. A. (2021). NeuroKit2: A Python toolbox for neurophysiological signal processing. "
                "Behavior Research Methods, 53(4), 1689–1696. https://doi.org/10.3758/s13428-020-01516-y")

    def __init__(self, rhythm: RhythmParams | None = None):
        self.rhythm = rhythm or RhythmParams()

    @property
    def version(self) -> str:
        try:
            return f"{_nk().__version__}+adapter{ADAPTER_VERSION}"
        except Exception:  # noqa: BLE001
            return f"n/a+adapter{ADAPTER_VERSION}"

    def available(self) -> tuple[bool, str]:
        try:
            _nk()
            return True, ""
        except Exception as e:  # noqa: BLE001
            return False, f"neurokit2 not installed ({type(e).__name__})"

    def params(self) -> dict:
        return {"clean": "neurokit", "peaks": "neurokit", "quality": "template correlation + noise (as checkmate-basic) + zhao2018 fuzzy",
                "delineate_input": "cleaned, QRS polarity corrected",
                "delineate": "prominence",
                "intervals": {"qrs_ms": QRS_MS, "r_side_ms": R_SIDE_MS, "qt_ms": QT_MS, "pr_ms": PR_MS,
                              "min_valid_share": MIN_VALID_SHARE, "max_qrs_iqr_ms": MAX_QRS_IQR_MS},
                "rhythm": self.rhythm.to_dict()}

    def analyze(self, inp: AnalysisInput) -> AnalysisResult:
        nk = _nk()
        fs = inp.fs
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clean = nk.ecg_clean(np.asarray(inp.mv, dtype=float), sampling_rate=fs, method="neurokit")
            _, info = nk.ecg_peaks(clean, sampling_rate=fs, method="neurokit", correct_artifacts=False)
            beats = np.asarray(info["ECG_R_Peaks"], dtype=int)

            polarity = qrs_polarity(clean, beats, fs)
            base_q = assess_quality(inp.mv, fs, beats, clean, polarity, self.rhythm)
            reasons = list(base_q.reasons)
            if len(beats) >= 5:
                try:
                    label = nk.ecg_quality(clean, rpeaks=beats, sampling_rate=fs, method="zhao2018", approach="fuzzy")
                    if str(label).lower().startswith("unacceptable") and "noisy" not in reasons:
                        reasons.append("noisy")
                except Exception:  # noqa: BLE001
                    pass
            q = Quality(ok=not reasons, reasons=reasons, score=base_q.score)

            metrics, hints = metrics_and_hints(beats, fs, inp.duration_s, q.ok, self.rhythm)
            waves: dict[str, list[int | None]] = {}
            if len(beats) >= 5:
                try:
                    _, w = nk.ecg_delineate(polarity * clean, rpeaks=beats, sampling_rate=fs, method="prominence")
                    waves = {k.removeprefix("ECG_").lower(): _ints(w[k]) for k in _WAVE_KEYS if k in w}
                except Exception:  # noqa: BLE001
                    waves = {}
        if waves:
            iv, waves = intervals(waves, beats, fs)
            qt = iv["qt_ms"]
            rr_s = (metrics.get("rr_mean_ms") or 0) / 1000
            p_found = waves.get("p_peaks", [])
            metrics.update({
                **iv,
                "qtc_bazett_ms": round(float(qt / np.sqrt(rr_s)), 1) if qt and rr_s > 0 else None,
                "p_wave_detected_pct": round(100 * sum(v is not None for v in p_found) / len(p_found), 1)
                if p_found else None,
            })
        metrics["polarity"] = int(polarity)
        return AnalysisResult(engine=self.key, engine_name=self.name, engine_version=self.version,
                              params=self.params(), quality=q, beats=[int(b) for b in beats], metrics=metrics,
                              hints=hints, waves=waves)
