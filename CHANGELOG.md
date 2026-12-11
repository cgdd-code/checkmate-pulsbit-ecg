# Changelog

All notable changes. Format based on [Keep a Changelog](https://keepachangelog.com/), versions follow
[Semantic Versioning](https://semver.org/) (`0.x` = experimental). Versions up to 0.4.0 were tagged retroactively on
the development history; the code of those versions still reports `0.1.0.dev0` and the working title “EKG-Archiv”.

## [Unreleased]

### Added
- Project website on GitHub Pages (https://cgdd-code.github.io/checkmate-pulsbit-ecg/), English and German: features with screenshots, device and
  protocol findings with verification, third-party components, notes on experimental status, vibe coding, unsigned
  builds and an FAQ. Built from `site/index.template.html` by `tools/make_site.py` (`.github/workflows/pages.yml`).

### Documentation
- First hardware test on **Windows 11** with the Checkme Plus (`protocol/05` §13): USB (hidapi) and Bluetooth (bleak/WinRT)
  work in the scripts, the CLI and the GUI. Bluetooth needs no pairing on Windows either (H20 closed for Windows), and
  USB and Bluetooth downloads are byte-identical. Setting the clock was tested once. Windows only enumerates the device
  while USB mode is on; the troubleshooting tables in the user guide say so now.

## [0.8.2] – 2026-12-11

### Fixed
- **NeuroKit2 intervals (QRS, QT, QTc, PR) were systematically wrong** (adapter 1, delineation “dwt”: QRS on
  average +82 ms too wide on the PhysioNet QT Database; noticed on a device recording with QRS 95 ms vs. 168 ms).
  Adapter 2 uses the “prominence” delineation, checks every beat boundary for plausibility and gives no intervals
  rather than wrong ones (QTDB: QRS mean error 23 ms). Engine version `…+adapter2`; please re-run **Analyse …**.
- “Skip recordings that already have a result” now only counts results of the current engine version, so outdated
  results are recalculated (GUI and CLI).

### Added
- The calendar can be collapsed to one line “Calendar selection: X day(s) selected” (arrow; selection keeps filtering,
  remembered).
- `tools/validate_engines.py --db qtdb`: QRS/QT/PR against the manual annotations of the QT Database.

## [0.8.1] – 2026-12-11

### Added
- Details above the ECG can be collapsed (arrow, Ctrl+I) to one line: date, person, duration, HR, QRS, QTc, device
  finding, analysis hint, note. Remembered.
- Program icon (window, Windows .exe, macOS app) and a drawing of the supported device in READMEs and user guide
  (own drawing, no vendor logo). Sources `packaging/icon.svg`, `docs/images/device.svg`; `tools/make_icons.py`.
- Note on how the program was made (“vibe coding” with an AI coding assistant) in READMEs, user guide and About dialog.

## [0.8.0] – 2026-12-10

### Added
- **Paper settings:** 25/50 mm/s, 5/10/20 mm/mV and “invert” (screen and PDF report, remembered).
- **Caliper:** drag on the ECG to measure time (ms, resulting rate /min) and voltage (mV); Esc or a click removes it.
- **Overview strip** of the whole recording above the paper; a click jumps there.
- Tabs **Median beat** (all beats aligned at the R peak, median of the normal beats, premature beats orange) and
  **Rhythm** (tachogram, Poincaré plot with SD1/SD2, RR histogram); optional PDF page “Median beat and rhythm”.
- **Notes and symptoms** per recording (fixed symptom tags plus free text): list column, details, PDF reports, JSON
  export and manifest. Archive schema 3 (table `recording_note`; migration after the automatic backup).
- Filter **Only:** device finding not regular, analysis hints (any, AF, premature beats, slow, fast), note, symptom;
  heart-rate range.
- **Trend …** (Ctrl+T): heart rate, QTc, QRS, ST and RMSSD of the list over time, abnormal recordings red, symptoms
  ringed, click selects the recording; trend charts also in the PDF trend report.
- **Compare …** two recordings: curves one below the other on the same paper and median beats on top of each other.

### Changed
- The selection panel scrolls if the window is small; the note column sits before the device finding.
- `analysis/rr.py`: premature-beat rule moved to `premature_indices()` (same results, engine versions unchanged).

### Fixed
- Analysis dialog: the progress bar was updated from the worker thread (rare crash); now queued to the GUI thread.

## [0.7.0] – 2026-12-10

### Added
- **Built-in help** (toolbar “Help”, F1): the user guide with pictures in its own window, in the interface language;
  table of contents jumps to the chapters, back/forward/contents buttons. The guide files are shipped with the built
  programs; `--selftest` checks them.
- Screenshots in README and user guide (English and German), made from synthetic data with
  `tools/make_screenshots.py`; `tests/synth.py` gained `device_file()`.

### Changed
- READMEs explain why the program exists (vendor software: Bluetooth and automatic analysis only in the phone app,
  PC program only USB and without analysis) and describe the features in detail.
- User guide rewritten: overview of the window, download first, filter profiles, meaning of every analysis hint and
  its limits, export formats, settings, keyboard shortcuts, more troubleshooting.

## [0.6.1] – 2026-12-10

### Added
- **Large ECG view** (toolbar, Ctrl+L): hides selection, calendar and list; state is remembered.
- **◀ / ▶** buttons (Alt+Left/Right) to step through the recordings of the list, also in the large view.
- About dialog lists the analysis engines with version; the third-party engine **NeuroKit2** is named with license
  (MIT), copyright, project link and reference, plus the further open-source components.
- `THIRD_PARTY_NOTICES.md` (licenses of bundled components), shipped in the built programs together with
  NeuroKit2's license file.
- Engines carry their origin (`third_party`, `license`, `copyright`, `url`, `citation`).

### Changed
- Calendar: selected days are shown with a green check mark and frame instead of a dark red background; Qt's own blue
  highlight of the last clicked date is gone; tooltip with the number of recordings per day.

## [0.6.0] – 2026-12-10

### Added
- **Automatic analysis (hints, never diagnoses)** with an open plugin interface (`analysis/`):
  - own engine **Checkmate Basic** (numpy/scipy): R peaks (Pan-Tompkins-like, automatic polarity), signal quality
    (flat line, clipping, noise, beat-template correlation), HR, RR statistics, SDNN, RMSSD, pNN50, LF/HF (≥ 2 min),
    hints for irregular rhythm compatible with atrial fibrillation, slow/fast heart rate, premature beats;
  - optional engine **NeuroKit2** (`uv sync --extra analysis`, included in the built programs): same rhythm rules on
    its own beat detection, plus QRS, QT, QTc (Bazett) and PR from P/QRS/T delineation;
  - results stored in the archive in addition to the recording, with engine name, version and parameters;
  - GUI: **Analyse …** (toolbar, context menu), automatic analysis after reading (setting), analysis panel,
    R-peak marks on the paper; reports show the analysis and marks; exports add JSON results, a beat CSV, EDF+
    annotations and a WFDB `.qrs` annotation file; command `analyze` in the CLI;
  - `tools/validate_engines.py` and [docs/validation.md](docs/validation.md): results on MIT-BIH Arrhythmia and
    MIT-BIH AF Database (PhysioNet).
- macOS app bundle and DMG via PyInstaller (`scripts/build_macos.sh`, `packaging/`). Ad-hoc signed, not
  notarised; `Info.plist` carries the Bluetooth usage text, the disclaimer and the no-affiliation notice.
- Windows program (ZIP with `Checkmate Pulsbit ECG.exe`) built by GitHub Actions for every version tag and attached
  to the GitHub release (`.github/workflows/release.yml`). Not signed (SmartScreen warning).
- `--selftest [file]` for the GUI program: checks that all lazily loaded parts (hidapi, Bluetooth backend,
  translations, analysis engines) are bundled; used after every build.

### Changed
- Archive schema 2 (table `analysis`); older archives are migrated automatically after the start-up backup. Older
  program versions refuse to open a schema-2 archive.
- EDF+ exports reserve 512 bytes per data record for annotations (program notice and analysis hints).
- GitHub Actions use the Node-24 versions of checkout, setup-python and upload-artifact.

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
