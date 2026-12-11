# Checkmate Pulsbit ECG

[Website](https://cgdd-code.github.io/checkmate-pulsbit-ecg/) · [Deutsch](README.de.md) · [User guide](docs/GUIDE.md) · [Protocol & file formats](protocol/README.md) · [Changelog](CHANGELOG.md)

> **Experimental software – not a medical device – not a medical diagnosis.**
> Device findings and any analyses shown by this program are hints only. If you have symptoms, see a doctor.

Desktop program for **macOS and Windows** that reads single-lead ECG recordings from a **Checkme Plus** device over
**USB or Bluetooth LE**, keeps them in a local archive, shows them on ECG paper, analyses them automatically (as hints),
exports them in open formats and prints reports for the doctor.

![Main window with calendar, recording list, automatic analysis and ECG on millimetre paper](docs/images/en/main.png)

<img src="docs/images/device.svg" align="right" width="200" alt="Drawing of the Checkme Plus">

**Supported device:** only the **Checkme Plus** (USB device type 53, shown as “Pulsebit EX” by the vendor’s Windows app;
Bluetooth name `Pulsebit NNNN`; tested with firmware V2.2). Other Checkme or Pulsebit models are not supported.

> **No affiliation.** “Checkme”, “Pulsebit” and “ViHealth” are trademarks of their respective owners. This project is
> independent and has no affiliation whatsoever with the trademark owners or manufacturers; it is not endorsed or
> reviewed by them.

## Why this program?

The manufacturer does supply software for the device – but split across two programs, each with gaps
(as of the versions examined: ViHealth 2.75 for phones, Checkme Browser Pro 2.5.0 for PCs):

| | Phone app (ViHealth) | Vendor PC program (Checkme Browser Pro) | **Checkmate Pulsbit ECG** |
|---|---|---|---|
| Connection | Bluetooth | **USB only** | **USB and Bluetooth** |
| Automatic (AI) analysis | yes | **no** | yes, two open, rule-based engines – as hints |
| Computer | – | Windows | **macOS and Windows** |

So whoever wanted to keep and look at their recordings on a computer had to use the USB cable and do without automatic
analysis, and the PC program examined runs only on Windows. This project closes that gap: one desktop
program that reads the device the way you like, keeps everything in a local archive, adds an open and documented
analysis, open export formats and reports at true scale. The device protocol was worked out independently and is
documented in [protocol/](protocol/README.md) for anyone who wants to write their own software.

## Features

**Reading the device**
- USB (HID, no driver) or Bluetooth LE (no pairing); only new recordings are fetched, duplicates and conflicts are
  detected.
- Read-only: the only write command is setting the device clock, and only after you confirm.
- Recording lengths 30 s, 60 s and 5 min (5 min with cable electrodes).

**Archive and persons**
- Local SQLite archive; the original device files are stored unchanged (SHA-256), automatic backups on every start.
- Single-user and two-user mode (A/B): name the users, assign recordings later (one by one or in bulk), re-assign
  wrongly attributed ones; every change is logged with time and reason.

**Viewing**
- List with device values, device finding and your note; filter by person, period, calendar days (selected days with
  a check mark), abnormality (device finding, analysis hint, symptom) and heart-rate range.
- ECG on millimetre paper with calibration pulse: 25/50 mm/s, 5/10/20 mm/mV, invert; fit to window or real size.
- **Caliper** to measure intervals (ms, /min) and voltages (mV) directly on the paper; overview strip of the whole
  recording.
- **Median beat** (all beats on top of each other, premature beats marked) and **rhythm plots** (tachogram, Poincaré
  plot, RR histogram).
- **Large ECG view** that hides everything else, and ◀/▶ to step through recordings.
- **Compare** two recordings: curves one below the other and median beats on top of each other.
- Switchable zero-phase filters: profiles Raw/Monitor/Diagnostic or custom (high-pass, median baseline, low-pass,
  50/60 Hz notch, smoothing). The original data never change.

**Automatic analysis – hints, never a diagnosis**
- Open plugin interface with two engines: **Checkmate Basic** (own, R peaks, signal quality, heart rate variability,
  hints for irregular rhythm compatible with atrial fibrillation, slow/fast heart rate, premature beats) and
  **[NeuroKit2](https://github.com/neuropsychology/NeuroKit)** (additionally P/QRS/T delineation: QRS, QT, QTc, PR).
- A signal-quality check comes first; no rhythm hints from poor signals.
- Results stored with engine name and version; R peaks marked on the paper, in reports and exports.
- Validated against the public PhysioNet databases: [docs/validation.md](docs/validation.md).

**Notes and trend**
- **Notes and symptoms** per recording (palpitations, dizziness, after exercise, …) – in the list, reports and exports.
- **Trend** per person: heart rate, QTc, QRS, ST and RMSSD over weeks and months; abnormal recordings in red.

**Reports and export**
- PDF reports for the doctor: detailed (optionally with median beat and rhythm page), compact, trend with charts –
  A4 landscape, true scale, analysis and notes included.
- Exports: original device files, CSV, JSON, EDF+, WFDB – one recording, a selection, the list or everything.

**And also**
- English and German user interface; more languages without code changes ([TRANSLATING.md](TRANSLATING.md)).
- Built-in help (F1) – the [user guide](docs/GUIDE.md) with pictures.
- Command line for scripting (`read`, `list`, `export`, `report`, `analyze`).

| Large ECG view with caliper | Median beat | Rhythm plots |
|---|---|---|
| ![Large ECG view with caliper](docs/images/en/large.png) | ![Median beat](docs/images/en/median.png) | ![Rhythm plots](docs/images/en/rhythm.png) |

| Trend | Comparison | PDF report |
|---|---|---|
| ![Trend](docs/images/en/trend.png) | ![Comparison](docs/images/en/compare.png) | ![PDF report](docs/images/en/report.png) |

The screenshots show synthetic data and invented persons.

## Download and installation

- **Windows:** every release has `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` under
  [Releases](https://github.com/cgdd-code/checkmate-pulsbit-ecg/releases) – unzip, start
  `Checkmate Pulsbit ECG.exe`. Not signed, so SmartScreen asks once: “More info” → “Run anyway”.
- **macOS (Apple Silicon):** `checkmate-pulsbit-ecg-X.Y.Z-macos-arm64.dmg` from the same releases – open it and
  drag the app to Applications. It is ad-hoc signed, not notarised: on the first start choose System Settings →
  Privacy & Security → “Open Anyway” (older macOS: right-click → Open). Or build it yourself (for the architecture of
  the build Mac):

  ```bash
  ./scripts/build_macos.sh
  ```

- **From source** (macOS, Windows, Linux for development):

  ```bash
  ./scripts/setup.sh                 # Windows: powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
  uv run checkmate-pulsbit-ecg-gui
  ```

## Help

- In the program: toolbar **Help** or **F1**.
- [User guide](docs/GUIDE.md): installation, reading the device, persons, viewing, analysis, reports, export,
  shortcuts, troubleshooting.

## How this program was made (vibe coding)

This application was created by **“vibe coding”**: the program code, the documentation, the device documentation in
`protocol/`, the drawings and the icon were written largely by an AI coding assistant (**Claude Code** by Anthropic),
guided step by step by a human who set the goals, chose the features, tested the program on the real device and
reviewed the results. Nothing here was written line by line by an experienced medical-software developer.

The code is covered by automated tests and the analysis was checked against public reference data, but there can still
be errors that a classic development and review process would have found. This is one more reason why the program is
**not a medical device** and its results are hints only.

## Status

| Part | State |
|---|---|
| USB and Bluetooth protocol, file formats | done, tested on the device (macOS) |
| Archive, persons, assignment history, backups | done |
| Filters, exports, PDF reports | done |
| Automatic analysis (own engine, NeuroKit2) | done, validated on PhysioNet |
| User interface (PySide6/Qt), built-in help | done |
| Windows program | built on every release; **not yet tested with the device** |
| 60 s / 5 min recordings | supported, not yet verified with a real recording |

## Repository layout

| Path | Content |
|---|---|
| `src/checkmate_pulsbit_ecg/` | application (protocol, device, archive, dsp, analysis, export, gui) |
| `tests/` | tests (synthetic data only) |
| `protocol/` | **stand-alone** documentation of the device, protocols and file formats – for anyone writing their own software |
| `docs/` | user guide (EN/DE) with screenshots, validation, requirements |
| `packaging/`, `scripts/` | app build (PyInstaller), setup and build scripts |
| `tools/` | developer tools (translations, engine validation, screenshots) |

## Data protection

Recordings are health data. The program stores them only locally and sends nothing anywhere. Never commit real device
data to a repository; tests and screenshots use synthetic data.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The documentation in `protocol/` is part of this repository and shares its
license. Third-party components (NeuroKit2, Qt for Python, NumPy, SciPy, …) and their licenses:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
