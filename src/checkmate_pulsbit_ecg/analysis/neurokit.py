"""Engine „NeuroKit2“ (optional, ``uv sync --extra analysis``): R-Zacken, Signalqualität, P/QRS/T-Abgrenzung.

Die Rhythmus-Hinweise nutzen dieselben Regeln wie die eigene Engine (``rr.py``), damit Unterschiede nur aus der
Schlagerkennung kommen. Die Intervalle (QRS, QT, PR) sind bei Handelektroden unsicher: Vergleichswerte zum Gerät.
"""

from __future__ import annotations

import warnings

import numpy as np

from .base import AnalysisInput, AnalysisResult, Quality
from .builtin import assess_quality, qrs_polarity
from .rr import RhythmParams, metrics_and_hints

ADAPTER_VERSION = "1"  # Version dieses Adapters; die Engine-Version enthält zusätzlich die NeuroKit2-Version

_WAVE_KEYS = ("ECG_P_Onsets", "ECG_P_Peaks", "ECG_P_Offsets", "ECG_Q_Peaks", "ECG_R_Onsets", "ECG_R_Offsets",
              "ECG_S_Peaks", "ECG_T_Onsets", "ECG_T_Peaks", "ECG_T_Offsets")


def _nk():
    import neurokit2 as nk

    return nk


def _ints(values) -> list[int | None]:
    return [None if v is None or (isinstance(v, float) and np.isnan(v)) else int(v) for v in values]


def _median_ms(a: list[int | None], b: list[int | None], fs: float) -> float | None:
    d = [(y - x) / fs * 1000 for x, y in zip(a, b) if x is not None and y is not None and y > x]
    return round(float(np.median(d)), 1) if d else None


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
                "delineate": "dwt", "rhythm": self.rhythm.to_dict()}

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
                    _, w = nk.ecg_delineate(polarity * clean, rpeaks=beats, sampling_rate=fs, method="dwt")
                    waves = {k.removeprefix("ECG_").lower(): _ints(w[k]) for k in _WAVE_KEYS if k in w}
                except Exception:  # noqa: BLE001
                    waves = {}
        if waves:
            qrs = _median_ms(waves.get("r_onsets", []), waves.get("r_offsets", []), fs)
            qt = _median_ms(waves.get("r_onsets", []), waves.get("t_offsets", []), fs)
            pr = _median_ms(waves.get("p_onsets", []), waves.get("r_onsets", []), fs)
            rr_s = (metrics.get("rr_mean_ms") or 0) / 1000
            p_found = waves.get("p_peaks", [])
            metrics.update({
                "qrs_ms": qrs, "qt_ms": qt, "pr_ms": pr,
                "qtc_bazett_ms": round(qt / np.sqrt(rr_s), 1) if qt and rr_s > 0 else None,
                "p_wave_detected_pct": round(100 * sum(v is not None for v in p_found) / len(p_found), 1)
                if p_found else None,
            })
        metrics["polarity"] = int(polarity)
        return AnalysisResult(engine=self.key, engine_name=self.name, engine_version=self.version,
                              params=self.params(), quality=q, beats=[int(b) for b in beats], metrics=metrics,
                              hints=hints, waves=waves)
