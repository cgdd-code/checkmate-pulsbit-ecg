import json
import sqlite3

import numpy as np
import pytest

from checkmate_pulsbit_ecg.analysis import AnalysisInput, AnalysisResult
from checkmate_pulsbit_ecg.analysis.base import Hint, Quality
from checkmate_pulsbit_ecg.analysis import registry
from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine
from checkmate_pulsbit_ecg.archive import Archive
from checkmate_pulsbit_ecg.archive.store import SCHEMA_VERSION

from .synth import dlc_record, ecg_file, ecg_mv

FS = 250.0
RNG = np.random.default_rng(1)
CASES = {
    "regular": (np.full(35, 60 / 70), "no_rhythm_abnormality_detected"),
    "af": (RNG.uniform(0.45, 1.1, 40), "irregular_rhythm_af_suspected"),
    "brady": (np.full(44, 60 / 45), "bradycardia"),
    "tachy": (np.full(60, 0.5), "tachycardia"),
    "premature": (np.array([0.85] * 10 + [0.55, 1.15] + [0.85] * 20), "premature_beats"),
}


def _engines():
    return [e for e in registry.engines() if e.available()[0]]


def _hits(beats, truth, tol=int(0.05 * FS)):
    b = np.asarray(beats)
    return sum(1 for t in truth if len(b) and np.min(np.abs(b - t)) <= tol)


@pytest.mark.parametrize("engine", _engines(), ids=lambda e: e.key)
@pytest.mark.parametrize("case", list(CASES))
@pytest.mark.parametrize("invert", [False, True])
def test_engines_find_beats_and_hints(engine, case, invert):
    rr, expected = CASES[case]
    mv, truth = ecg_mv(rr, invert=invert, seed=3)
    res = engine.analyze(AnalysisInput(mv, FS))
    assert res.quality.ok, res.quality.reasons
    assert len(res.beats) == len(truth)
    assert _hits(res.beats, truth) >= len(truth) - 1
    assert expected in [h.code for h in res.hints]
    assert res.metrics["hr_bpm"] == pytest.approx(60 / np.mean(rr), rel=0.02)
    # immer JSON-fähig und verlustfrei zurücklesbar
    again = AnalysisResult.from_dict(json.loads(json.dumps(res.to_dict())))
    assert again.hints[0].code == res.hints[0].code and again.beats == res.beats


@pytest.mark.parametrize("engine", _engines(), ids=lambda e: e.key)
def test_bad_signal_gives_no_rhythm_hints(engine):
    noise = np.random.default_rng(0).normal(0, 0.3, 7501)
    res = engine.analyze(AnalysisInput(noise, FS))
    assert not res.quality.ok
    assert res.hints == []
    flat = engine.analyze(AnalysisInput(np.zeros(7501), FS))
    assert not flat.quality.ok and flat.hints == []


def test_hrv_frequency_domain_only_for_long_recordings():
    eng = BasicEngine()
    short, _ = ecg_mv(np.full(35, 0.85))
    long, _ = ecg_mv(0.85 + 0.03 * np.sin(np.arange(350) / 5))
    assert "lf_hf" not in eng.analyze(AnalysisInput(short, FS)).metrics
    assert "lf_hf" in eng.analyze(AnalysisInput(long, FS)).metrics


def test_input_is_not_modified():
    mv, _ = ecg_mv(np.full(35, 0.85))
    before = mv.copy()
    for e in _engines():
        e.analyze(AnalysisInput(mv, FS))
    assert np.array_equal(mv, before)


def test_registry_lists_basic_engine():
    keys = [e.key for e in registry.engines()]
    assert keys[0] == "checkmate-basic" and "neurokit2" in keys
    assert registry.engine("checkmate-basic").available() == (True, "")


def _archive_with_one(tmp_path):
    a = Archive(tmp_path)
    name = "20261201080000"
    a.import_files("SN-TEST", dlc_record(name), {name: ecg_file(hr=70)})
    return a, a.recordings()[0]["record_uuid"]


def test_archive_stores_analysis_next_to_raw_data(tmp_path):
    a, uuid = _archive_with_one(tmp_path)
    raw = a.ecg_bytes(uuid)
    res = BasicEngine().analyze(AnalysisInput.from_ecg(a.ecg(uuid)))
    a.save_analysis(uuid, res)
    a.save_analysis(uuid, res)  # gleiche Version + Parameter → ersetzt, keine Dublette
    assert len(a.analyses(uuid)) == 1
    assert a.latest_analyses(uuid)["checkmate-basic"].beats == res.beats
    assert a.analyzed_engines() == {uuid: {"checkmate-basic"}}
    assert a.ecg_bytes(uuid) == raw
    a.close()


def test_migration_v1_to_current_keeps_data_and_backs_up(tmp_path):
    a, uuid = _archive_with_one(tmp_path)
    a.close()
    db = sqlite3.connect(tmp_path / "archiv.sqlite")
    db.execute("DROP TABLE analysis")
    db.execute("UPDATE meta SET value = '1' WHERE key = 'schema_version'")
    db.commit()
    db.close()
    b = Archive(tmp_path)
    assert b.setting("schema_version") == str(SCHEMA_VERSION) == "3"
    assert [r["record_uuid"] for r in b.recordings()] == [uuid]
    assert b.analyses(uuid) == []
    backups = list((tmp_path / "backups").glob("archiv-*.sqlite"))
    old = sqlite3.connect(backups[-1])
    assert old.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == "1"
    old.close()
    b.close()


def test_newer_schema_is_refused_untouched(tmp_path):
    a, _ = _archive_with_one(tmp_path)
    a.set_setting("schema_version", "99")
    a.close()
    with pytest.raises(RuntimeError):
        Archive(tmp_path)
    assert not (tmp_path / "backups").exists() or not list((tmp_path / "backups").glob("*"))


def test_migration_v2_to_v3_adds_notes(tmp_path):
    a, uuid = _archive_with_one(tmp_path)
    a.close()
    db = sqlite3.connect(tmp_path / "archiv.sqlite")
    db.execute("DROP TABLE recording_note")
    db.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")
    db.commit()
    db.close()
    b = Archive(tmp_path)
    assert b.setting("schema_version") == "3"
    assert not b.note(uuid)
    b.set_note(uuid, "  nach dem Treppensteigen ", ["after_exercise", "palpitations"])
    n = b.note(uuid)
    assert n.text == "nach dem Treppensteigen" and n.tags == ("palpitations", "after_exercise")
    assert b.notes() == {uuid: n}
    with pytest.raises(ValueError):
        b.set_note(uuid, "x", ["unknown_tag"])
    with pytest.raises(KeyError):
        b.set_note("no-such-uuid", "x")
    b.set_note(uuid, "", [])
    assert b.notes() == {}
    b.close()


def test_hint_codes_from_latest_result(tmp_path):
    a, uuid = _archive_with_one(tmp_path)
    assert a.hint_codes() == {}
    a.save_analysis(uuid, _result("x", hints=[Hint("premature_beats")], created="2026-01-01T00:00:00"))
    a.save_analysis(uuid, _result("x", version="2", hints=[Hint("tachycardia")], created="2026-01-02T00:00:00"))
    a.save_analysis(uuid, _result("y", hints=[Hint("bradycardia")], created="2026-01-01T00:00:00"))
    assert a.hint_codes() == {uuid: {"tachycardia", "bradycardia"}}
    a.close()


def _result(engine, version="1", hints=(), created="2026-01-01T00:00:00"):
    return AnalysisResult(engine, engine, version, {}, Quality(True), hints=list(hints), created_at=created)


def test_analyzed_engines_counts_only_current_version(tmp_path):
    a, uuid = _archive_with_one(tmp_path)
    a.save_analysis(uuid, _result("x", version="1"))
    assert a.analyzed_engines() == {uuid: {"x"}}
    assert a.analyzed_engines({"x": "1"}) == {uuid: {"x"}}
    assert a.analyzed_engines({"x": "2"}) == {}  # ältere Version: wird beim Überspringen neu berechnet
    a.close()


def _waves(beats, on, off, p_off, p_on, t_off):
    return {"r_onsets": [b - on for b in beats], "r_offsets": [b + off for b in beats],
            "p_offsets": [b - p_off for b in beats], "p_onsets": [b - p_on for b in beats],
            "t_offsets": [b + t_off for b in beats]}


def test_intervals_plausible_and_withheld():
    from checkmate_pulsbit_ecg.analysis.neurokit import intervals

    beats = list(range(200, 7000, 200))
    # schmaler QRS: 10 + 12 Samples = 88 ms, QT (10 + 90) = 400 ms, PR (40 - 10) = 120 ms
    iv, w = intervals(_waves(beats, 10, 12, 20, 40, 90), beats, 250.0)
    assert iv["qrs_ms"] == 88.0 and iv["qt_ms"] == 400.0 and iv["pr_ms"] == 120.0
    assert iv["intervals_valid_pct"] == 100.0 and w["r_onsets"][0] == 190
    # R-Beginn vor dem P-Ende (wie im Problemfall): Intervalle werden nicht ausgegeben
    iv, w = intervals(_waves(beats, 25, 15, 20, 40, 90), beats, 250.0)
    assert iv["qrs_ms"] is None and iv["qt_ms"] is None and iv["pr_ms"] is None
    assert iv["intervals_valid_pct"] == 0.0 and w["r_onsets"][0] is None
    # stark streuende Breiten: ebenfalls keine Angabe
    wild = _waves(beats, 10, 12, 20, 40, 90)
    wild["r_offsets"] = [b + (12 if i % 2 else 26) for i, b in enumerate(beats)]
    assert intervals(wild, beats, 250.0)[0]["qrs_ms"] is None
