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
