"""PDF-Berichte: alle Varianten, alle Aufnahmelängen, Seitenzahlen, Hinweistext."""

import asyncio

import pytest

from checkmate_pulsbit_ecg.config import use_headless_qt_if_needed  # noqa: E402

use_headless_qt_if_needed()
pytest.importorskip("PySide6.QtPdf")

from PySide6.QtPdf import QPdfDocument  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from checkmate_pulsbit_ecg import __version__  # noqa: E402
from checkmate_pulsbit_ecg.archive import Archive  # noqa: E402
from checkmate_pulsbit_ecg.device.session import download  # noqa: E402
from checkmate_pulsbit_ecg.dsp.filters import PROFILES  # noqa: E402
from checkmate_pulsbit_ecg.gui.report import create_report  # noqa: E402

from .synth import dlc_record, ecg_file  # noqa: E402
from .test_archive import _device  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def archive(app, tmp_path):
    a = Archive(tmp_path / "a")
    a.import_download(asyncio.run(download(_device())))
    for ts, sec in (("20261210090000", 60), ("20261210100000", 300)):
        a.import_files("SN-LONG", dlc_record(ts), {ts: ecg_file(seconds=sec, mode=3, extra=1)})
    yield a
    a.close()


def _pages(path):
    d = QPdfDocument()
    d.load(str(path))
    return d.pageCount(), d


def _uuid(a, name):
    return [r["record_uuid"] for r in a.recordings() if r["record_name"] == name]


@pytest.mark.parametrize("name,pages", [("20261201080000", 1), ("20261210090000", 2), ("20261210100000", 5)])
def test_detailed_pages_per_length(archive, tmp_path, name, pages):
    n, doc = _pages(create_report(archive, _uuid(archive, name), tmp_path / "r.pdf", "detailed"))
    assert n == pages
    text = doc.getAllText(0).text()
    assert "not a medical device" in text and "checkmate-pulsbit-ecg" in text and __version__ in text


def test_compact_trend_and_append(archive, tmp_path):
    all_ = [r["record_uuid"] for r in archive.recordings()]
    n_c, _ = _pages(create_report(archive, all_, tmp_path / "c.pdf", "compact"))
    n_t, doc = _pages(create_report(archive, all_, tmp_path / "t.pdf", "trend"))
    assert n_c >= 2 and n_t == 1 and "20261203" not in doc.getAllText(0).text()  # Datum formatiert
    assert "2026-12-03 20" in doc.getAllText(0).text()  # Textextraktion (pdfium) liefert „:“ teils als „)“
    n_a, _ = _pages(create_report(archive, all_[:1], tmp_path / "a.pdf", "detailed", add_trend=True))
    assert n_a == 2


def test_filter_noted(archive, tmp_path):
    _, doc = _pages(create_report(archive, _uuid(archive, NAME := "20261201080000"), tmp_path / "f.pdf",
                                  "detailed", PROFILES["monitor"]))
    assert "high-pass" in doc.getAllText(0).text() and NAME


def test_errors(archive, tmp_path):
    with pytest.raises(ValueError):
        create_report(archive, [], tmp_path / "x.pdf")
    with pytest.raises(ValueError):
        create_report(archive, _uuid(archive, "20261201080000"), tmp_path / "x.pdf", "poster")


def test_analysis_in_report(archive, tmp_path):
    from checkmate_pulsbit_ecg.analysis import AnalysisInput
    from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine

    all_ = [r["record_uuid"] for r in archive.recordings()]
    for u in all_:
        archive.save_analysis(u, BasicEngine().analyze(AnalysisInput.from_ecg(archive.ecg(u))))
    one = _uuid(archive, "20261201080000")
    _, doc = _pages(create_report(archive, one, tmp_path / "d.pdf", "detailed"))
    text = doc.getAllText(0).text()
    assert "hint, not a diagnosis" in text and "Checkmate Basic" in text
    _, doc = _pages(create_report(archive, one, tmp_path / "n.pdf", "detailed", include_analysis=False))
    assert "Checkmate Basic" not in doc.getAllText(0).text()
    for variant in ("compact", "trend"):
        _, doc = _pages(create_report(archive, all_, tmp_path / f"{variant}.pdf", variant))
        assert "No rhythm abnormality" in doc.getAllText(0).text().replace("\n", " ")


def test_scale_in_report(archive, tmp_path):
    from checkmate_pulsbit_ecg.gui import paper

    uid = _uuid(archive, "20261210090000")  # 60 s
    n, doc = _pages(create_report(archive, uid, tmp_path / "s.pdf", "detailed", scale=paper.Scale(50, 20, True)))
    assert n > 2  # 12 Zeilen à 5 s, doppelt hoch
    text = doc.getAllText(0).text()
    assert "50 mm/s" in text and "20 mm/mV" in text and "inverted" in text


def test_plots_page(archive, tmp_path):
    from checkmate_pulsbit_ecg.analysis import AnalysisInput
    from checkmate_pulsbit_ecg.analysis.builtin import BasicEngine

    uid = _uuid(archive, "20261210090000")
    archive.save_analysis(uid[0], BasicEngine().analyze(AnalysisInput.from_ecg(archive.ecg(uid[0]))))
    n0, _ = _pages(create_report(archive, uid, tmp_path / "a.pdf", "detailed"))
    n1, doc = _pages(create_report(archive, uid, tmp_path / "b.pdf", "detailed", with_plots=True))
    assert n1 == n0 + 1
    text = doc.getAllText(n1 - 1).text()
    assert "Median beat and rhythm" in text and "Poincaré" in text


def test_trend_charts_in_report(archive, tmp_path):
    all_ = [r["record_uuid"] for r in archive.recordings()]
    n, doc = _pages(create_report(archive, all_, tmp_path / "t.pdf", "trend"))
    text = doc.getAllText(0).text()
    assert "Heart rate (device)" in text and "QTc (device)" in text
