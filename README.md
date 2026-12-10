# Checkmate Pulsbit ECG

[Deutsch](README.de.md) · [User guide](docs/GUIDE.md) · [Protocol & file formats](protocol/README.md) · [Changelog](CHANGELOG.md)

> **Experimental software – not a medical device – not a medical diagnosis.**
> Device findings and any analyses shown by this program are hints only. If you have symptoms, see a doctor.

Desktop program (macOS, Windows) that reads single-lead ECG recordings from a **Checkme Plus** device over **USB** or
**Bluetooth LE**, keeps them in a local archive and shows, exports and prints them.

**Supported device:** only the **Checkme Plus** (USB device type 53, shown as “Pulsebit EX” by the vendor’s Windows app;
Bluetooth name `Pulsebit NNNN`; tested with firmware V2.2). Other Checkme or Pulsebit models are not supported.

> **No affiliation.** “Checkme”, “Pulsebit” and “ViHealth” are trademarks of their respective owners. This project is
> independent and has no affiliation whatsoever with the trademark owners or manufacturers; it is not endorsed or
> reviewed by them.

## Features

- Read the device over USB or Bluetooth; only new recordings are fetched, duplicates and conflicts are detected.
- Single-user and two-user mode (A/B). Name the users freely, assign recordings later (one by one or in bulk),
  re-assign wrongly attributed recordings; every change is logged with a timestamp.
- List, calendar (pick single days), period and person filters.
- ECG on millimetre paper (25 mm/s, 10 mm/mV, calibration pulse); switchable zero-phase filters
  (high-pass, median baseline, low-pass, 50/60 Hz notch, smoothing).
- Recording lengths 30 s, 60 s and 5 min.
- Exports: original device files, CSV, JSON, EDF+, WFDB – for one recording, a selection, a period or everything.
- PDF reports for the doctor: detailed, compact, trend table – A4 landscape, true scale.
- Local SQLite archive with immutable original files, automatic backups on every start (number configurable).
- English and German user interface; more languages can be added without code changes ([TRANSLATING.md](TRANSLATING.md)).
- Automatic analysis as **hints, never as diagnosis**, through an open plugin interface: own engine
  (R peaks, signal quality, heart rate variability, hints for irregular rhythm/atrial fibrillation, slow/fast heart
  rate, premature beats) and NeuroKit2 (additionally P/QRS/T delineation); results stored with engine name and version,
  R peaks marked on the paper, in reports and exports. Validation against PhysioNet: [docs/validation.md](docs/validation.md).
- Command line interface for scripting.

## Quick start

```bash
# macOS / Linux
./scripts/setup.sh
uv run checkmate-pulsbit-ecg-gui
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
uv run checkmate-pulsbit-ecg-gui
```

Details, Bluetooth permissions and troubleshooting: [docs/GUIDE.md](docs/GUIDE.md).

macOS app bundle (`dist/Checkmate Pulsbit ECG.app` and a DMG; ad-hoc signed, not notarised, built for the
architecture of the build Mac):

```bash
./scripts/build_macos.sh
```

Windows: every version tag builds `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` on GitHub Actions and attaches it to
the release (unzip, run `Checkmate Pulsbit ECG.exe`; not signed, so SmartScreen asks once: “More info” → “Run anyway”).

## Status

| Part | State |
|---|---|
| USB and Bluetooth protocol, file formats | done, tested on the device (macOS) |
| Archive, persons, assignment history, backups | done |
| Filters, exports, PDF reports | done |
| User interface (PySide6/Qt) | first version |
| Windows | tests run in CI; **not yet tested with the device** |
| 60 s / 5 min recordings | supported, not yet verified with a real recording |
| Analysis interface | planned |

## Repository layout

| Path | Content |
|---|---|
| `src/checkmate_pulsbit_ecg/` | application (protocol, device, archive, dsp, export, gui) |
| `tests/` | tests (synthetic data only) |
| `protocol/` | **stand-alone** documentation of the device, protocols and file formats – for anyone writing their own software |
| `docs/` | user guide (EN/DE), requirements |
| `scripts/` | setup scripts for macOS/Linux and Windows |
| `tools/` | developer tools (translations) |

## Data protection

Recordings are health data. The program stores them only locally. Never commit real device data to a repository;
tests use synthetic data.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The documentation in `protocol/` is part of this repository and shares its
license.
