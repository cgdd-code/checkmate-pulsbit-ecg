# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md

## Additional notes for Claude Code

### Running a subset of tests

```bash
uv run pytest tests/test_formats.py                 # one file
uv run pytest tests/test_export.py::test_name -q    # one test
uv run pytest -k "edf or wfdb"                      # by keyword
```

There is no linter/formatter configured in `pyproject.toml`; CI (`.github/workflows/`) runs only `uv run pytest -q` on
Ubuntu and Windows (not macOS). Real-device behaviour is therefore only verified manually.

### How the pieces fit together

- **Download flow:** `device/session.download(link, known, progress)` works against the `DeviceLink` protocol in
  `device/link.py` (`device_info`, `read_file`, `keepalive`, `close`). It reads `usr.dat` (optional) and `1dlc.dat`,
  skips recordings already in the archive and returns a `DownloadResult` of raw bytes. It never writes to the archive.
  `UsbLink` is synchronous `hidapi` wrapped in the async interface; `BleLink` uses `bleak` notifications.
- **GUI threading:** `gui/worker.ReadWorker` runs `asyncio.run(download(...))` in a background thread and emits the
  `DownloadResult` via a Qt signal. The SQLite `Archive` is used **only in the GUI thread**, which imports the result.
  Keep that split when adding device features.
- **Archive import:** raw device bytes go into the SHA-256 blob store unchanged; parsing (`device/formats.py`) produces
  the metadata rows. Everything downstream (views, filters, exports, reports) reads from the archive, not the device.
- **Rendering:** `gui/paper.py` draws in millimetres on a `QPainter`, so the same code renders the screen view and the
  PDF reports in `gui/report.py` at true scale.
- **Translatable domain texts** (device findings, measure mode) live in `gui/texts.py` as literal
  `QCoreApplication.translate("Texts", …)` calls; add new device flags there, not inline.
- **Headless Qt:** tests call `config.use_headless_qt_if_needed()`; reuse it in new GUI tests.

### Language conventions

Source code comments, docstrings and progress/log messages are German; user-facing UI strings are English source text
translated via Qt (see Translations rule above). Match the surrounding style.
