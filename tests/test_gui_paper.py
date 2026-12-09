import pytest

pytest.importorskip("PySide6")

from checkmate_pulsbit_ecg.gui import paper  # noqa: E402


@pytest.mark.parametrize("n,rows", [(7501, 3), (7500, 3), (15001, 6), (75001, 30), (7600, 4), (1, 1)])
def test_row_count(n, rows):
    assert paper.row_count(n, 250) == rows
