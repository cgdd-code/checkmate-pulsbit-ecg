"""Mittelwertschlag, RR-Folgen und Poincaré-Kennzahlen (dsp/beats.py)."""

import numpy as np
import pytest

from checkmate_pulsbit_ecg.dsp import beats as bm

from .synth import ecg_mv


def _pvc_rr(n=40, base=0.8):
    rr = np.full(n, base)
    for i in range(8, n - 1, 10):
        rr[i], rr[i + 1] = base * 0.6, base * 1.4
    return rr


def test_premature_mask_and_rr_series():
    mv, r = ecg_mv(_pvc_rr(), noise_mv=0.0)
    t, rr = bm.rr_series(r, 250)
    assert len(t) == len(rr) == len(r) - 1
    assert rr[0] == pytest.approx(800, abs=4)
    mask = bm.premature_mask(r, 250)
    assert list(np.flatnonzero(mask)) == [9, 19, 29, 39]


def test_median_beat_matches_template_and_skips_premature():
    mv, r = ecg_mv(_pvc_rr(), noise_mv=0.02, seed=3)
    bs = bm.beat_matrix(mv, 250, r)
    assert bs.beats.shape[1] == len(bs.t_ms)
    assert bs.premature.sum() >= 3
    assert bs.median is not None
    i0 = int(np.argmin(np.abs(bs.t_ms)))
    assert bs.median[i0] == pytest.approx(1.0, abs=0.1)  # R-Zacke ≈ 1 mV über der Grundlinie
    it = int(np.argmin(np.abs(bs.t_ms - 280)))
    assert bs.median[it] == pytest.approx(0.3, abs=0.08)  # T-Welle


def test_too_few_beats():
    mv, r = ecg_mv([0.8], noise_mv=0.0)  # 2 Schläge
    assert bm.beat_matrix(mv, 250, r).median is None
    assert bm.poincare_sd([800, 800]) == (None, None)


def test_poincare_sd_regular_vs_irregular():
    rng = np.random.default_rng(0)
    reg = 800 + rng.normal(0, 5, 100)
    irr = rng.uniform(450, 1100, 100)
    assert bm.poincare_sd(reg)[0] < 10 < bm.poincare_sd(irr)[0]


def test_wave_offsets():
    r = np.array([100, 300, 500])
    waves = {"t_peaks": [170, 370, None], "p_peaks": [60, 260, 460]}
    off = bm.wave_offsets_ms(waves, r, 250)
    assert off["t_peaks"] == pytest.approx(280)
    assert off["p_peaks"] == pytest.approx(-160)
