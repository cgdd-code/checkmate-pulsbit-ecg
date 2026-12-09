"""Umschaltbare Signalfilter für Anzeige, Bericht und Export (docs/07 R-FIL-1…3).

- Jeder Filter ist einzeln schaltbar; Standard ist „Roh“ (alles aus).
- Alle linearen Filter laufen nullphasig (vorwärts/rückwärts), damit QRS-Form und ST-Strecke nicht verschoben werden.
- Die Originaldaten bleiben unverändert; ``apply`` gibt ein neues Array zurück.
- ``FilterSpec.describe()`` liefert den Text für Bericht und Export-Metadaten.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np
from scipy import ndimage, signal

HIGHPASS_CHOICES = (0.05, 0.5)  # Hz: diagnostisch (ST-schonend) / Monitor
LOWPASS_CHOICES = (40.0, 100.0)  # Hz: Monitor / nahe diagnostisch
NOTCH_CHOICES = (50.0, 60.0)  # Hz: Netzfrequenz


@dataclass(frozen=True)
class FilterSpec:
    highpass_hz: float | None = None  # Butterworth 2. Ordnung, nullphasig
    median_baseline: bool = False  # zweistufiger Median 200 ms / 600 ms, Grundlinie abziehen
    lowpass_hz: float | None = None  # Butterworth 4. Ordnung, nullphasig
    notch_hz: float | None = None  # IIR-Kerbfilter, Q = 30, nullphasig
    smooth_samples: int = 0  # gleitender Mittelwert (0 = aus), zentriert

    @property
    def is_raw(self) -> bool:
        return self == FilterSpec()

    def describe(self) -> str:
        """Kurzbeschreibung (sprachneutral, für Bericht/Export)."""
        if self.is_raw:
            return "raw (no filter)"
        parts = []
        if self.median_baseline:
            parts.append("baseline: median 200/600 ms")
        if self.highpass_hz:
            parts.append(f"high-pass {self.highpass_hz:g} Hz (Butterworth 2, zero-phase)")
        if self.lowpass_hz:
            parts.append(f"low-pass {self.lowpass_hz:g} Hz (Butterworth 4, zero-phase)")
        if self.notch_hz:
            parts.append(f"notch {self.notch_hz:g} Hz (Q 30, zero-phase)")
        if self.smooth_samples > 1:
            parts.append(f"moving average {self.smooth_samples} samples")
        return "; ".join(parts)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "FilterSpec":
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})

    def with_(self, **kw) -> "FilterSpec":
        return replace(self, **kw)


PROFILES: dict[str, FilterSpec] = {
    "raw": FilterSpec(),
    "monitor": FilterSpec(highpass_hz=0.5, lowpass_hz=40.0, notch_hz=50.0),
    "diagnostic": FilterSpec(highpass_hz=0.05, lowpass_hz=100.0, notch_hz=50.0),
}


def apply(x: np.ndarray, fs: float, spec: FilterSpec) -> np.ndarray:
    """Filterkette anwenden. ``x`` in mV (oder Rohwerten), Ergebnis float64, gleiche Länge."""
    y = np.asarray(x, dtype=np.float64).copy()
    if spec.is_raw or len(y) == 0:
        return y
    nyq = fs / 2
    if spec.median_baseline:
        w1 = _odd(int(round(0.2 * fs)))
        w2 = _odd(int(round(0.6 * fs)))
        base = ndimage.median_filter(ndimage.median_filter(y, w1, mode="reflect"), w2, mode="reflect")
        y = y - base
    if spec.highpass_hz:
        _check(spec.highpass_hz, nyq)
        sos = signal.butter(2, spec.highpass_hz, btype="highpass", fs=fs, output="sos")
        y = signal.sosfiltfilt(sos, y, padtype="even", padlen=min(len(y) - 1, int(3 * fs)))
    if spec.notch_hz:
        _check(spec.notch_hz, nyq)
        b, a = signal.iirnotch(spec.notch_hz, 30.0, fs=fs)
        y = signal.filtfilt(b, a, y, padlen=min(len(y) - 1, 3 * max(len(a), len(b))))
    if spec.lowpass_hz:
        if spec.lowpass_hz < nyq:
            sos = signal.butter(4, spec.lowpass_hz, btype="lowpass", fs=fs, output="sos")
            y = signal.sosfiltfilt(sos, y)
    if spec.smooth_samples and spec.smooth_samples > 1:
        y = ndimage.uniform_filter1d(y, spec.smooth_samples, mode="nearest")
    return y


def _odd(n: int) -> int:
    return n if n % 2 else n + 1


def _check(f: float, nyq: float) -> None:
    if not 0 < f < nyq:
        raise ValueError(f"Grenzfrequenz {f} Hz außerhalb 0 … {nyq} Hz")
