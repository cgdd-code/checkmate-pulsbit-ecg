import pytest

pytest.importorskip("PySide6")

from checkmate_pulsbit_ecg.gui import paper  # noqa: E402


@pytest.mark.parametrize("n,rows", [(7501, 3), (7500, 3), (15001, 6), (75001, 30), (7600, 4), (1, 1)])
def test_row_count(n, rows):
    assert paper.row_count(n, 250) == rows


def test_scale_sizes():
    s50 = paper.Scale(speed_mm_s=50)
    assert s50.row_seconds == 5.0
    assert paper.row_count(7501, 250, s50.row_seconds) == 6
    w25, h25 = paper.strip_size_mm(7501, 250)
    w50, h50 = paper.strip_size_mm(7501, 250, scale=s50)
    assert w25 == w50 == paper.LEFT_MM + 250
    assert h50 == 2 * h25
    assert paper.strip_size_mm(7501, 250, scale=paper.Scale(gain_mm_mv=20))[1] == 2 * h25
    assert paper.strip_size_mm(7501, 250, scale=paper.Scale(gain_mm_mv=5))[1] == h25


@pytest.mark.parametrize("scale", [paper.Scale(), paper.Scale(50, 20), paper.Scale(25, 5, True)])
def test_locate_matches_drawing(scale):
    rh = scale.row_height()
    base = rh * paper.baseline_ratio()
    # 2. Zeile, 1,2 s nach Zeilenbeginn, 0,5 mV über der Grundlinie
    x = paper.LEFT_MM + 1.2 * scale.speed_mm_s
    y = rh + base - 0.5 * scale.gain_mm_mv
    row, t, mv = paper.locate(x, y, 7501, 250, scale)
    assert row == 1
    assert t == pytest.approx(scale.row_seconds + 1.2)
    assert mv == pytest.approx(-0.5 if scale.invert else 0.5)
    assert paper.locate(2.0, y, 7501, 250, scale) is None  # Eichzacken-Rand
