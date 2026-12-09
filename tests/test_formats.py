import os
from pathlib import Path

import pytest

from checkmate_pulsbit_ecg.device import formats

from .synth import dlc_record, ecg_file, users_file


def test_dlc_list():
    data = dlc_record("20261209134626", hr=72) + dlc_record("20261209152249", hr=65, user=2, short_result=1)
    recs = formats.parse_dlc_list(data)
    assert [r.record_name for r in recs] == ["20261209134626", "20261209152249"]
    assert recs[0].hr == 72 and recs[0].user_slot == 0
    assert recs[1].user_slot == 2 and recs[1].short_result == 1


def test_dlc_bad_length():
    with pytest.raises(formats.FormatError):
        formats.parse_dlc_list(b"\x00" * 18)


def test_ecg_file():
    e = formats.parse_ecg_file(ecg_file(hr=70, mode=6))
    assert e.hr == 70 and e.qrs_ms == 90 and e.qt_ms == 380 and e.st_mv == 0.05
    assert e.measure_mode.lead == "Chest Lead" and e.measure_mode.electrodes == "internal"
    assert len(e.samples) == 7500 and e.duration_s == 30.0
    assert e.diagnosis.regular and e.diagnosis.flags == ["regular"]
    assert abs(e.millivolts.max() - 1.0) < 0.05  # 780 LSB ≈ 1 mV


def test_ecg_diagnosis_bits():
    assert formats.parse_ecg_file(ecg_file(result=0xFFFFFFFF)).diagnosis.poor_signal
    assert formats.DeviceDiagnosis(0x21).flags == ["fast_hr", "afib"]


def test_ecg_size_mismatch():
    with pytest.raises(formats.FormatError):
        formats.parse_ecg_file(ecg_file()[:-2])


def test_users():
    u = formats.parse_users(users_file())
    assert [x.name for x in u] == ["A", "B", "C", "D"]


# Optional: echte, lokal vorliegende Gerätedateien (nie im Repo). CHECKMATE_PULSBIT_ECG_TESTDATA=<Ordner mit 1dlc.dat + Aufnahmen>
REAL = os.environ.get("CHECKMATE_PULSBIT_ECG_TESTDATA")


@pytest.mark.skipif(not REAL, reason="CHECKMATE_PULSBIT_ECG_TESTDATA nicht gesetzt")
def test_real_device_files():
    d = Path(REAL)
    recs = formats.parse_dlc_list((d / "1dlc.dat").read_bytes())
    parsed = 0
    for r in recs:
        p = d / r.record_name
        if p.exists():
            e = formats.parse_ecg_file(p.read_bytes())
            assert e.nominal_duration_s in formats.ALLOWED_DURATIONS_S and not e.plausibility_warnings()
            assert e.diagnosis.poor_signal or e.hr == r.hr
            parsed += 1
    assert parsed > 0


@pytest.mark.parametrize("seconds,mode,warn", [
    (30, 1, []), (60, 6, []), (300, 3, []), (300, 4, []),
    (300, 1, ["long_recording_without_cable:mode_1"]),
    (45, 1, ["unusual_duration:45s"]),
])
def test_recording_lengths(seconds, mode, warn):
    e = formats.parse_ecg_file(ecg_file(seconds=seconds, mode=mode, extra=1))
    assert e.nominal_duration_s == seconds and len(e.samples) == seconds * 250 + 1
    assert e.plausibility_warnings() == warn
