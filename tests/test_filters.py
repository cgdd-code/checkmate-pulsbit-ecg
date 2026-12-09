import numpy as np
import pytest

from checkmate_pulsbit_ecg.dsp.filters import PROFILES, FilterSpec, apply

FS = 250


def _tone(f, n=FS * 30):
    t = np.arange(n) / FS
    return np.sin(2 * np.pi * f * t)


def _amp(y):
    core = y[FS * 5 : -FS * 5]  # Ränder ignorieren
    return (core.max() - core.min()) / 2


def test_raw_is_identity_and_copy():
    x = _tone(5)
    y = apply(x, FS, PROFILES["raw"])
    assert np.array_equal(x, y) and y is not x


def test_highpass_removes_baseline_keeps_qrs_band():
    assert _amp(apply(_tone(0.1), FS, FilterSpec(highpass_hz=0.5))) < 0.1
    assert _amp(apply(_tone(10), FS, FilterSpec(highpass_hz=0.5))) == pytest.approx(1, abs=0.02)


def test_notch_50():
    y = apply(_tone(50) + _tone(10), FS, FilterSpec(notch_hz=50))
    assert np.allclose(y[FS * 5 : -FS * 5], _tone(10)[FS * 5 : -FS * 5], atol=0.05)


def test_lowpass_40():
    assert _amp(apply(_tone(80), FS, FilterSpec(lowpass_hz=40))) < 0.05
    assert _amp(apply(_tone(5), FS, FilterSpec(lowpass_hz=40))) == pytest.approx(1, abs=0.02)


def test_zero_phase_no_peak_shift():
    x = np.zeros(FS * 10)
    x[FS * 5] = 1.0  # „R-Zacke“
    y = apply(x, FS, PROFILES["diagnostic"])
    assert int(np.argmax(y)) == FS * 5


def test_median_baseline():
    t = np.arange(FS * 30) / FS
    spikes = np.zeros_like(t)
    spikes[::FS] = 1.0
    drift = 0.8 * np.sin(2 * np.pi * 0.2 * t)
    y = apply(spikes + drift, FS, FilterSpec(median_baseline=True))
    assert abs(np.median(y)) < 0.02 and y[FS * 10] == pytest.approx(1, abs=0.05)


def test_describe_and_roundtrip():
    s = PROFILES["monitor"]
    assert "notch 50 Hz" in s.describe() and FilterSpec.from_dict(s.to_dict()) == s
    assert PROFILES["raw"].describe() == "raw (no filter)"


def test_invalid_cutoff():
    with pytest.raises(ValueError):
        apply(_tone(5), FS, FilterSpec(highpass_hz=200))
