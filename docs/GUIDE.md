# User guide

[Deutsch](ANLEITUNG.md)

> **Experimental software – not a medical device – not a medical diagnosis.**

## 1. Requirements

- A **Checkme Plus** device (see [README](../README.md)), with the supplied USB cable or Bluetooth.
- macOS 12 or newer, or Windows 10/11 (64-bit). Linux works for development; device access is untested there.
- [uv](https://docs.astral.sh/uv/) – installs the right Python version and all libraries. The setup scripts install it
  if it is missing.
- Git, to clone the repository.

## 2. Installation

### macOS

```bash
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
./scripts/setup.sh          # installs uv if needed, Python 3.12, dependencies; runs the tests
```

USB access uses the `hidapi` Python package, which brings its own library; Homebrew’s `hidapi` is not required.

### Windows

```powershell
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

No driver is needed: the device is a standard HID device. Bluetooth uses the Windows Bluetooth stack (WinRT).

### Manual setup (any system)

```bash
uv sync --extra gui --extra analysis   # create .venv with all dependencies (analysis = NeuroKit2, optional)
uv run pytest               # optional: run the tests
```

## 3. Start

```bash
uv run checkmate-pulsbit-ecg-gui
```

On the first start you have to confirm the notice “experimental software, not a medical device”.
The language follows the system; change it under **Settings → Language** (takes effect after a restart).

**Archive location:** macOS `~/Library/Application Support/checkmate-pulsbit-ecg`, Windows
`%LOCALAPPDATA%\checkmate-pulsbit-ecg`. An archive of the predecessor version (“ekg-archiv”) is copied over
automatically on the first start; the old folder is left untouched.

## 4. Reading the device

### Bluetooth

1. Switch on Bluetooth on the device.
2. Click **Read via Bluetooth**. You are asked whether to also set the device clock to the computer’s time; this is the
   only command that writes to the device.
3. The program looks for `Pulsebit …`, connects (no pairing) and loads only new recordings.

macOS asks once for Bluetooth permission for the terminal (or the app). Without it, the error says “Bluetooth device is
turned off”.

### USB

1. Connect the cable. Click **Read via USB** first, then switch on **USB mode** on the device.
2. The program waits until the device answers and reads everything in one go.
3. The device leaves USB mode after each session. To read again, switch USB mode on again.

## 5. Persons and assignment

- Device users A and B are created automatically as “User A” / “User B”. Rename them under **Persons**.
- Recordings from single-user mode are first “not assigned”. Select them (Shift/Ctrl for several), right-click →
  **Assign … to**. You can give a reason.
- Wrongly attributed recordings are re-assigned the same way. **Assignment history** shows every change; the device’s
  original attribution is always kept.

## 6. Viewing

- Filter the list by person, period or by clicking days in the calendar (days with recordings are highlighted, selected
  days get a green check mark; hovering a day shows the number of recordings).
- **Large ECG view** (toolbar, Ctrl+L / Cmd+L) hides selection, calendar and list so the ECG fills the window;
  **◀ / ▶** (Alt+← / Alt+→) step to the previous/next recording of the list, also in the large view.
- The ECG is shown on millimetre paper, 10 s per row. **Fit to window width** (default) uses the full width; switch it
  off to use the zoom slider (100 % ≈ real size).
- Filters: choose a profile (Raw, Monitor, Diagnostic) or switch single filters. The original data never change.

### Automatic analysis (hint, not a diagnosis)

**Analyse …** (toolbar or context menu) runs the analysis engines on the selected recordings, the list or the whole
archive. New recordings are analysed automatically after reading (switch off under **Settings**).

- **Checkmate Basic** (own engine): R peaks, signal quality, heart rate, RR statistics, heart rate variability
  (SDNN, RMSSD, pNN50; LF/HF only for 5-minute recordings), hints for an irregular rhythm compatible with atrial
  fibrillation, slow/fast heart rate and premature beats.
- **NeuroKit2**: the same rhythm rules on its own R-peak detection, plus QRS, QT, QTc and PR from P/QRS/T
  delineation – with hand electrodes these intervals are uncertain; compare them with the device values.
- If the signal quality is insufficient, no rhythm hints are given.
- Results are stored in addition to the recording, with engine name, version and parameters. **Mark R peaks** shows
  the beats of the first engine on the paper.
- Heart rate variability from 30-s recordings is only indicative.

## 7. Export

**Export …** writes a folder with the chosen formats: original files (re-importable), CSV, JSON, EDF+, WFDB.
Choose selected recordings, all in the list or the whole archive. The display filter can be applied (not to originals).
Every export contains `LIESMICH.txt` and `export_manifest.json` with program version and notices.
Stored analysis results go into the JSON (`automatic_analysis`), a beat list `csv/<basis>_beats.csv`, EDF+ annotations
and a WFDB annotation file `wfdb/<basis>.qrs` (beats as “Q”, unclassified); can be switched off in the dialog.

## 8. PDF report

**Report (PDF) …** creates a report for the doctor:

- **Detailed:** header with times, person, device, lead, device measurements and finding, then the complete curve
  (30 s = 1 page, 5 min = 5 pages).
- **Compact:** one line and the first 10 s per recording.
- **Trend:** table of the device measurements; can also be appended to the other variants.

Stored analysis results (hints, with engine and version) and the R-peak marks are included; can be switched off.

Print at **100 % / actual size** – then 25 mm = 1 s and the calibration pulse is 10 mm = 1 mV.

## 9. Settings and backups

A backup of the database is made on every start (folder `backups`). The number kept is set under **Settings**
(default 10, 0 = off).

## 10. Command line

```bash
uv run checkmate-pulsbit-ecg --help
uv run checkmate-pulsbit-ecg read --usb
uv run checkmate-pulsbit-ecg list
uv run checkmate-pulsbit-ecg export --all --out ~/Desktop/ecg-export
uv run checkmate-pulsbit-ecg report --all --variant trend --out ~/Desktop/trend.pdf --lang en
uv run checkmate-pulsbit-ecg analyze --all                     # all installed engines, only missing results
uv run checkmate-pulsbit-ecg analyze --all --engine neurokit2 --force
```

## 11. Troubleshooting

| Problem | Solution |
|---|---|
| USB: program keeps waiting | USB mode on the device switched on? Cable connected directly (no hub)? After a finished session, switch USB mode on again. |
| USB on Windows: device not found | Check Device Manager → “Human Interface Devices”; another program (vendor software) may hold the device – close it. |
| Bluetooth: “turned off” on macOS | System Settings → Privacy & Security → Bluetooth: allow Terminal/the app. |
| Bluetooth: device not found | Bluetooth mode on the device active? Vendor app on the phone disconnected? |
| Unusual length / “5-minute recording without cable” | Shown as a note only; the recording is still imported. |

## 12. Development

See [AGENTS.md](../AGENTS.md), [TRANSLATING.md](../TRANSLATING.md) and [protocol/](../protocol/README.md).
