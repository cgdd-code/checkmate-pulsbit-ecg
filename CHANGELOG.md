# Changelog

All notable changes. Format based on [Keep a Changelog](https://keepachangelog.com/), versions follow
[Semantic Versioning](https://semver.org/) (`0.x` = experimental). Versions up to 0.4.0 were tagged retroactively on
the development history; the code of those versions still reports `0.1.0.dev0` and the working title “EKG-Archiv”.

## [Unreleased]

### Added
- macOS app bundle and DMG via PyInstaller (`scripts/build_macos.sh`, `packaging/`). Ad-hoc signed, not
  notarised; `Info.plist` carries the Bluetooth usage text, the disclaimer and the no-affiliation notice.
- Windows program (ZIP with `Checkmate Pulsbit ECG.exe`) built by GitHub Actions for every version tag and attached
  to the GitHub release (`.github/workflows/release.yml`). Not signed (SmartScreen warning).
- `--selftest [file]` for the GUI program: checks that all lazily loaded parts (hidapi, Bluetooth backend,
  translations) are bundled; used after every build.

## [0.5.1] – 2026-12-09

### Fixed
- Windows: PDF reports created from the command line had no text (Qt platform “offscreen” loads no system fonts
  there). “offscreen” is now only used on Linux without a display.
- Export tests read files explicitly as UTF-8 (failed on Windows).

## [0.5.0] – 2026-12-09

### Changed
- Project renamed to **Checkmate Pulsbit ECG** (`checkmate-pulsbit-ecg`, package `checkmate_pulsbit_ecg`,
  commands `checkmate-pulsbit-ecg` and `checkmate-pulsbit-ecg-gui`). Project URL points to the GitHub repository.
- Default file names for exports/reports are English (`ecg-export-…`, `ecg-report-….pdf`) and go to the desktop
  reported by the OS (also OneDrive desktops on Windows).

### Added
- `protocol/`: stand-alone documentation of the Checkme Plus (device identity, USB/BLE protocols, file formats,
  hardware test logs, JSON schema, read-only test scripts) with English and German overviews. Serial numbers and
  measured values anonymised.
- Notice of no affiliation with the trademark owners (README, About dialog, exports); About dialog names the supported device.
- Automatic one-time copy of the archive and settings of the predecessor (“ekg-archiv”).
- README (English, German), user guide (`docs/GUIDE.md`, `docs/ANLEITUNG.md`), `AGENTS.md`, setup scripts for
  macOS/Linux and Windows, GitHub Actions CI (Ubuntu, Windows), `.gitattributes`.

## [0.4.0] – 2026-12-09

### Added
- PDF reports: detailed (header + complete curve, multi-page for long recordings), compact (first 10 s per recording),
  trend table; optional appended trend table. A4 landscape, true scale 25 mm/s and 10 mm/mV, disclaimer on every page.
- Report dialog in the GUI, `report` command in the CLI.

## [0.3.0] – 2026-12-09

### Added
- Graphical user interface (PySide6): selection by person, period and calendar days; recording list; ECG on
  millimetre paper with switchable filters, zoom and fit-to-width; read via USB/Bluetooth in a background thread;
  assignment by context menu with history; dialogs for persons, export, settings, about; first-start disclaimer.
- German and English translations (Qt `.ts`), tooling and guide for further languages.

## [0.2.0] – 2026-12-09

### Added
- Switchable zero-phase signal filters (high-pass 0.05/0.5 Hz, median baseline, low-pass 40/100 Hz, notch 50/60 Hz,
  smoothing) with profiles raw/monitor/diagnostic.
- Exports: original files (re-importable), CSV, JSON, EDF+, WFDB with manifest and notices.
- Support for recording lengths 30 s, 60 s and 5 min with plausibility notes; EDF+ records without zero padding.

## [0.1.0] – 2026-12-09

### Added
- Core library: CRC-8, USB HID (AC frames) and BLE (AA/55 frames) protocols, parsers for `1dlc.dat`, `usr.dat` and the
  waveform file, USB and BLE links with the tested USB session rule, download session.
- Local archive: SQLite + immutable originals (SHA-256), UUID per recording, duplicate/conflict detection, persons A/B,
  assignment with history, backups on every start.
- Command line interface. Reading over USB and BLE verified on a real device (byte-identical results).

[0.5.1]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/cgdd-code/checkmate-pulsbit-ecg/releases/tag/v0.1.0
