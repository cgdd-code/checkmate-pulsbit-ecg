import asyncio
import json

import numpy as np
import pyedflib
import pytest
import wfdb

from checkmate_pulsbit_ecg.archive import Archive
from checkmate_pulsbit_ecg.device import formats
from checkmate_pulsbit_ecg.device.session import download
from checkmate_pulsbit_ecg.dsp.filters import PROFILES
from checkmate_pulsbit_ecg.export import export_recordings

from .test_archive import _device

pytestmark = [pytest.mark.filterwarnings("ignore:rdrecord is deprecated:DeprecationWarning"),
              pytest.mark.filterwarnings("ignore:rdann is deprecated:DeprecationWarning")]


@pytest.fixture
def archive(tmp_path):
    a = Archive(tmp_path / "data")
    a.import_download(asyncio.run(download(_device())))
    pa = next(p for p in a.persons() if p.default_label == "A")
    a.rename_person(pa.person_id, "Erika Muster")
    yield a
    a.close()


def test_export_all_formats(archive, tmp_path):
    uuids = [r["record_uuid"] for r in archive.recordings()]
    res = export_recordings(archive, uuids, tmp_path / "exp")
    d = res.directory
    rows = archive.recordings()
    basis = f"20261203_200000_{rows[3]['serial']}"
    ecg = archive.ecg(rows[3]["record_uuid"])

    # Original + 1dlc.dat sind wieder importierbar und byte-identisch
    assert (d / "original" / rows[3]["record_name"]).read_bytes() == archive.ecg_bytes(rows[3]["record_uuid"])
    recs = formats.parse_dlc_list((d / "original" / "1dlc.dat").read_bytes())
    assert [r.record_name for r in recs] == [r["record_name"] for r in rows]
    re = Archive(tmp_path / "reimport")
    rep = re.import_files("SN-TEST", (d / "original" / "1dlc.dat").read_bytes(),
                          {r.record_name: (d / "original" / r.record_name).read_bytes() for r in recs})
    assert len(rep.added) == 4
    re.close()

    # CSV
    lines = (d / "csv" / f"{basis}.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "time_s,raw,mv" and len(lines) == 7501
    t, raw, mv = lines[1].split(",")
    assert int(raw) == ecg.samples[0] and float(mv) == pytest.approx(ecg.millivolts[0], abs=1e-4)

    # JSON
    j = json.loads((d / "json" / f"{basis}.json").read_text(encoding="utf-8"))
    assert j["person"] == "Erika Muster" and j["device_user_slot"] == "A"
    assert j["program"]["disclaimer"]["de"].startswith("Experimentelle Software")
    assert len(j["samples_raw"]) == 7500 and j["assignment_history"][0]["source"] == "device"

    # EDF+ mit Referenzbibliothek lesen
    with pyedflib.EdfReader(str(d / "edf" / f"{basis}.edf")) as e:
        assert e.signals_in_file == 1 and e.getSampleFrequency(0) == 250
        assert e.getPhysicalDimension(0) == "mV" and e.getPatientName() == "Erika Muster"
        sig = e.readSignal(0)
        assert len(sig) == 7500 and np.allclose(sig, ecg.millivolts, atol=2e-3)
        assert "not a medical device" in e.readAnnotations()[2][0]
        assert e.getStartdatetime().isoformat() == "2026-12-03T20:00:00"

    # WFDB mit Referenzbibliothek lesen
    rec = wfdb.rdrecord(str(d / "wfdb" / basis))
    assert rec.fs == 250 and rec.units == ["mV"]
    assert np.allclose(rec.p_signal[:, 0], ecg.millivolts, atol=1e-6)
    assert any("not a medical device" in c for c in rec.comments)

    m = json.loads((d / "export_manifest.json").read_text(encoding="utf-8"))
    assert m["count"] == 4 and m["filter"]["description"] == "raw (no filter)"
    assert "kein Medizinprodukt" in (d / "LIESMICH.txt").read_text(encoding="utf-8")


def test_export_filtered_keeps_original(archive, tmp_path):
    row = archive.recordings()[0]
    res = export_recordings(archive, [row["record_uuid"]], tmp_path / "f", ["original", "wfdb", "json"],
                            spec=PROFILES["monitor"])
    d = res.directory
    assert (d / "original" / row["record_name"]).read_bytes() == archive.ecg_bytes(row["record_uuid"])
    rec = wfdb.rdrecord(str(next((d / "wfdb").glob("*.hea")).with_suffix("")))
    assert not np.allclose(rec.p_signal[:, 0], archive.ecg(row["record_uuid"]).millivolts, atol=1e-3)
    assert any("high-pass 0.5 Hz" in c for c in rec.comments)
    j = json.loads(next((d / "json").glob("*.json")).read_text(encoding="utf-8"))
    assert j["filter"]["spec"]["notch_hz"] == 50


def test_export_unknown_format(archive, tmp_path):
    with pytest.raises(ValueError):
        export_recordings(archive, [], tmp_path / "x", ["pdf"])


@pytest.mark.parametrize("n", [7500, 7501])
def test_edf_exact_length(tmp_path, n):
    import datetime as dt

    from checkmate_pulsbit_ecg.export.edf import write_edf

    x = (np.arange(n) % 500 - 250).astype("<i2")
    write_edf(tmp_path / "t.edf", x, 250, formats.MV_PER_LSB, dt.datetime(2026, 12, 9, 15, 50, 26), None, "dev")
    with pyedflib.EdfReader(str(tmp_path / "t.edf")) as e:
        assert e.getNSamples()[0] == n
        assert e.getFileDuration() == pytest.approx(n / 250)
        assert np.allclose(e.readSignal(0, digital=True), x)


@pytest.mark.parametrize("seconds", [30, 60, 300])
def test_edf_wfdb_all_device_lengths(tmp_path, seconds):
    from checkmate_pulsbit_ecg.export.edf import MAX_RECORD_BYTES, record_samples

    from .synth import dlc_record, ecg_file

    a = Archive(tmp_path / "a")
    data = ecg_file(seconds=seconds, mode=3, extra=1)
    rep = a.import_files("SN", dlc_record("20261210100000"), {"20261210100000": data})
    assert not rep.warnings
    res = export_recordings(a, rep.added, tmp_path / "e", ["edf", "wfdb", "json"])
    ecg = formats.parse_ecg_file(data)
    n = seconds * 250 + 1
    assert 2 * record_samples(n, 250) + 60 <= MAX_RECORD_BYTES
    with pyedflib.EdfReader(str(next((res.directory / "edf").glob("*.edf")))) as e:
        assert e.getNSamples()[0] == n and e.getFileDuration() == pytest.approx(n / 250)
        assert np.array_equal(e.readSignal(0, digital=True), ecg.samples)
    rec = wfdb.rdrecord(str(next((res.directory / "wfdb").glob("*.hea")).with_suffix("")))
    assert rec.sig_len == n
    j = json.loads(next((res.directory / "json").glob("*.json")).read_text(encoding="utf-8"))
    assert j["nominal_duration_s"] == seconds and j["duration_s"] == pytest.approx(n / 250)
    a.close()


def test_export_includes_analysis(archive, tmp_path):
    from checkmate_pulsbit_ecg.analysis import AnalysisInput
    from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine

    row = archive.recordings()[0]
    u = row["record_uuid"]
    res_a = BasicEngine().analyze(AnalysisInput.from_ecg(archive.ecg(u)))
    archive.save_analysis(u, res_a)
    res = export_recordings(archive, [u], tmp_path / "a", ["csv", "json", "edf", "wfdb"])
    d = res.directory
    doc = json.loads(next((d / "json").glob("*.json")).read_text(encoding="utf-8"))
    results = doc["automatic_analysis"]["results"]
    assert results[0]["engine"] == "checkmate-basic" and results[0]["beats"] == res_a.beats
    beats_csv = next((d / "csv").glob("*_beats.csv")).read_text(encoding="utf-8").splitlines()
    assert len(beats_csv) == len(res_a.beats) + 1
    ann = wfdb.rdann(str(next((d / "wfdb").glob("*.hea")).with_suffix("")), "qrs")
    assert list(ann.sample) == res_a.beats and set(ann.symbol) == {"Q"}
    with pyedflib.EdfReader(str(next((d / "edf").glob("*.edf")))) as e:
        texts = list(e.readAnnotations()[2])
    assert any(t.startswith("auto hint checkmate-basic") for t in texts)
    # ohne Analyse: kein Schlag-CSV, keine .qrs
    res2 = export_recordings(archive, [u], tmp_path / "b", ["csv", "wfdb"], include_analysis=False)
    assert not list((res2.directory / "csv").glob("*_beats.csv"))
    assert not list((res2.directory / "wfdb").glob("*.qrs"))


def test_export_includes_note(archive, tmp_path):
    u = archive.recordings()[0]["record_uuid"]
    archive.set_note(u, "nach dem Kaffee", ["palpitations"])
    res = export_recordings(archive, [u], tmp_path / "n", ["json"])
    doc = json.loads(next((res.directory / "json").glob("*.json")).read_text(encoding="utf-8"))
    assert doc["note"]["text"] == "nach dem Kaffee" and doc["note"]["tags"] == ["palpitations"]
    manifest = json.loads((res.directory / "export_manifest.json").read_text(encoding="utf-8"))
    assert manifest["records"][0]["note"]["tags"] == ["palpitations"]
