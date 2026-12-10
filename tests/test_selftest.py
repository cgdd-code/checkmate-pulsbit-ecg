from checkmate_pulsbit_ecg import selftest


def test_selftest_reports_ok(tmp_path):
    report = tmp_path / "selftest.txt"
    assert selftest.run(str(report)) == 0
    text = report.read_text(encoding="utf-8")
    assert "RESULT: OK" in text
    assert "translations" in text
