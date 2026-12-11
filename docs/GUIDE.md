# User guide

[Deutsch](ANLEITUNG.md)

> **Experimental software – not a medical device – not a medical diagnosis.**
> Device findings and automatic analyses are hints only. If you have symptoms, see a doctor.

> **Vibe-coded.** This program was written largely by an AI coding assistant (Claude Code by Anthropic) under the
> guidance of a human who tested it on the real device. It is covered by automated tests but may contain errors –
> another reason why its results are hints only.

This guide is also built into the program: toolbar **Help** or **F1**.

**Contents:** [1 Overview](#1-overview) · [2 Installation](#2-installation) · [3 First start](#3-first-start) ·
[4 Reading the device](#4-reading-the-device) · [5 Persons](#5-persons-and-assignment) ·
[6 Viewing](#6-viewing-recordings) · [7 Automatic analysis](#7-automatic-analysis-hint-not-a-diagnosis) ·
[8 PDF report](#8-pdf-report) · [9 Export](#9-export) · [10 Settings](#10-settings-and-backups) ·
[11 Shortcuts](#11-keyboard-shortcuts) · [12 Command line](#12-command-line) ·
[13 Troubleshooting](#13-questions-and-troubleshooting) · [14 Development](#14-development)

## 1. Overview

![Main window](images/en/main.png)

The main window has four areas:

| Area | Purpose |
|---|---|
| **Toolbar** (top) | read the device, report, export, analysis, trend, large ECG view, persons, settings, help, about |
| **Selection** (left) | filter by person and period; **calendar** to pick single days |
| **List** (right) | the recordings that match the selection, newest last; device values and device finding |
| **ECG area** (bottom) | filter and paper settings, details, automatic analysis (collapsible); tabs ECG / median beat / rhythm |

The divider between list and ECG area can be dragged. All data are kept in a local archive on your computer; nothing is
sent anywhere.

## 2. Installation

### Ready-made program

- **Windows 10/11 (64-bit):** download `checkmate-pulsbit-ecg-X.Y.Z-windows-x64.zip` from the
  [releases](https://github.com/cgdd-code/checkmate-pulsbit-ecg/releases), unzip it and start
  `Checkmate Pulsbit ECG.exe`. The program is not signed: SmartScreen asks once – “More info” → “Run anyway”.
  No driver is needed; the device is a standard HID device, Bluetooth uses the Windows Bluetooth stack.
- **macOS 12 or newer (Apple Silicon):** download `checkmate-pulsbit-ecg-X.Y.Z-macos-arm64.dmg` from the same
  releases, open it and drag the app to Applications. It is ad-hoc signed, not notarised: on the first start choose
  System Settings → Privacy & Security → **Open Anyway** (older macOS: right-click → **Open**). For Intel Macs build
  the app yourself with `./scripts/build_macos.sh`.

### From the source code

Requirements: Git and [uv](https://docs.astral.sh/uv/) (the setup scripts install uv if it is missing).

```bash
# macOS / Linux
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
./scripts/setup.sh          # uv, Python 3.12, dependencies; runs the tests
uv run checkmate-pulsbit-ecg-gui
```

```powershell
# Windows (PowerShell)
git clone https://github.com/cgdd-code/checkmate-pulsbit-ecg.git
cd checkmate-pulsbit-ecg
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
uv run checkmate-pulsbit-ecg-gui
```

Manual setup on any system: `uv sync --extra gui --extra analysis` (`analysis` = NeuroKit2, optional).
USB uses the Python package `hidapi`, which brings its own library; Homebrew’s `hidapi` is not required.

## 3. First start

- Confirm the notice “experimental software, not a medical device”. It stays visible in the status bar, on every report
  page and in every export.
- The language follows the system; change it under **Settings → Language** (takes effect after a restart).
- **Archive folder:** macOS `~/Library/Application Support/checkmate-pulsbit-ecg`, Windows
  `%LOCALAPPDATA%\checkmate-pulsbit-ecg`. It contains the database, the unchanged original files and the backups. An
  archive of the predecessor version (“ekg-archiv”) is copied over automatically; the old folder is left untouched.

## 4. Reading the device

![Drawing of the Checkme Plus](images/device.png)

**Supported device:** only the **Checkme Plus** – the hand-held single-lead ECG with a colour display, a round thumb
electrode on the right and an on/off button above it (USB device type 53, Bluetooth name `Pulsebit NNNN`). Other
Checkme or Pulsebit models are not supported.

The program only **reads** from the device. The single exception is setting the device clock, and only if you confirm
it. Recordings already in the archive are skipped, so you can read as often as you like.

### Bluetooth

1. Switch on Bluetooth on the device. Disconnect the vendor’s phone app if it is connected.
2. Click **Read via Bluetooth**. You are asked whether to also set the device clock to the computer’s time.
3. The program looks for `Pulsebit …`, connects (no pairing needed) and loads the new recordings. A progress dialog
   shows each file.

macOS asks once for Bluetooth permission for the app (or the terminal). Without it, the error says “Bluetooth device is
turned off”.

### USB

1. Connect the cable directly (no hub). Click **Read via USB** first, then switch on **USB mode** on the device.
2. The program waits until the device answers and reads everything in one go.
3. The device leaves USB mode after each session. To read again, switch USB mode on again.

After reading, new recordings are analysed automatically (can be switched off under **Settings**).

## 5. Persons and assignment

- Device users A and B are created automatically as “User A” / “User B”. Rename them under **Persons** – e.g. with the
  real names of the people who use the device.
- Recordings from single-user mode are first “not assigned”. Select them (Shift/Ctrl for several), right-click →
  **Assign … to**. You can give a reason.
- Wrongly attributed recordings are re-assigned the same way. **Assignment history** (right-click) shows every change
  with time and reason; the device’s original attribution is always kept.

## 6. Viewing recordings

### List and calendar

![Calendar with selected days](images/en/calendar.png)

- **Person** and **Period** narrow the list.
- **Only:** shows only recordings with a device finding that is not regular, with an analysis hint (any, irregular
  rhythm/atrial fibrillation, premature beats, slow or fast heart rate), with a note or a particular symptom.
  **HR** limits the device heart rate to a range. Together with **Report → All recordings in the list** this gives e.g.
  “all abnormal recordings of the last three months” for the doctor.
- **Calendar:** days with recordings are tinted red and bold. Click days to select them – selected days get a
  **green check mark** and frame, and the list shows only these days. Click again to deselect; **Clear day selection**
  removes all. Hovering a day shows the number of recordings. Today has a thin blue outline.
- The small arrow in front of the calendar title collapses the calendar to one line, “Calendar selection: X day(s)
  selected”; the selection keeps filtering the list. The setting is remembered.
- The list shows date/time, duration, person, device user, heart rate, lead, electrodes, your **note** and the
  **device finding** (abnormal findings in red), oldest first.

### Large ECG view and stepping through recordings

![Large ECG view](images/en/large.png)

- **Large ECG view** (toolbar, Ctrl+L, on macOS Cmd+L) hides selection, calendar and list so the ECG fills the window.
  Press it again to return. The setting is remembered.
- **◀ / ▶** at the left of the filter bar (Alt+← / Alt+→) step to the previous/next recording of the list – also in
  the large view.

### ECG paper and caliper

- The ECG is drawn on millimetre paper with a calibration pulse. **Paper:** 25 or 50 mm/s (one row = 10 or 5 s) and
  5, 10 or 20 mm/mV; **Invert** turns the curve upside down (e.g. if the electrodes were swapped). The setting is
  remembered and also used for PDF reports.
- **Caliper:** drag on the ECG with the mouse. The line shows the time (ms) and the resulting rate (/min) – e.g. from
  one R peak to the next – and the voltage difference (mV). A click or Esc removes it.
- **Details on/off:** the small arrow left of the details (Ctrl+I) collapses device values and analysis into a
  single line with date, person, duration, heart rate, QRS, QTc, device finding, analysis hint and note. Hover over it
  to see the whole line. The setting is remembered.
- Above the paper, the **overview strip** shows the whole recording; the blue frame is the visible part, a click jumps
  there (useful for 5-minute recordings).
- **Fit to window width** (default) uses the full width; switch it off to use the **Zoom** slider (100 % ≈ real size).
- **Mark R peaks** shows the beats found by the automatic analysis as small triangles.

### Median beat and rhythm

The tabs below the details switch between **ECG**, **Median beat** and **Rhythm**. Both plots use the R peaks of the
automatic analysis; without an analysis they stay empty.

![Median beat](images/en/median.png)

- **Median beat:** all beats aligned at the R peak, on top of each other (grey); the median of the normal beats in
  black, premature beats orange. P wave, QRS, ST segment and T wave are much easier to see than in a single noisy beat.
  Grid: 1 small box = 40 ms × 0.1 mV.

![Rhythm plots](images/en/rhythm.png)

- **Tachogram:** heart rate of every single beat over time – shows pauses, premature beats and changes.
- **Poincaré plot:** each RR interval against the next. A regular rhythm forms a tight cluster on the diagonal; an
  irregular rhythm (as with atrial fibrillation) a wide cloud; premature beats separate islands (orange). SD1/SD2
  measure the short- and long-term spread.
- **RR intervals:** distribution of the beat intervals.

### Notes and symptoms

**Note …** (right of the paper settings, Ctrl+N, or right-click in the list) records symptoms and situation –
palpitations, racing heart, dizziness, chest pain, shortness of breath, at rest, after exercise, after medication,
routine check – plus free text. Notes appear in the list, the details, PDF reports and exports, and can be used in the
**Only:** filter. Telling the doctor what you felt during a recording is often as important as the curve itself.

### Trend and comparison

![Trend](images/en/trend.png)

- **Trend …** (toolbar, Ctrl+T) shows the recordings of the current list over time: heart rate, QTc, QRS and ST
  (device values) and RMSSD (analysis). Red points have an analysis hint or a device finding that is not regular,
  rings mark notes/symptoms. A click on a point shows that recording in the main window. Choose a person first to see
  one person’s course.
- **Compare …** (select two recordings, right-click) shows both curves one below the other on the same paper, each
  with its own caliper, and their median beats on top of each other – e.g. today against last month.

![Comparison of two recordings](images/en/compare.png)

### Filters

The original data never change; filters only affect the display (and, if chosen, reports and exports).

| Profile | Effect |
|---|---|
| **Raw** | unfiltered, exactly as recorded |
| **Monitor** | high-pass 0.5 Hz, low-pass 40 Hz, mains filter 50 Hz – calm baseline, good for rhythm |
| **Diagnostic** | high-pass 0.05 Hz, low-pass 100 Hz, mains 50 Hz – keeps the ST segment shape |
| **Custom** | any combination of high-pass, median baseline, low-pass, mains filter (50/60 Hz) and smoothing |

All filters are zero-phase (no time shift of the waves).

## 7. Automatic analysis (hint, not a diagnosis)

**Analyse …** (toolbar or right-click) runs the analysis engines on the selected recordings, all recordings of the list
or the whole archive. Results are stored in addition to the recording, with engine name, version and parameters; the
recording itself is never changed.

![Analysis dialog](images/en/analysis.png)

| Engine | What it does |
|---|---|
| **Checkmate Basic** (own engine) | R peaks, signal quality, heart rate, RR statistics, heart rate variability (SDNN, RMSSD, pNN50; LF/HF only for 5-minute recordings) and the rhythm hints below |
| **NeuroKit2** (third-party, MIT licence) | the same rhythm rules on its own R-peak detection, plus QRS, QT, QTc and PR from P/QRS/T delineation |

First a **signal-quality check** runs (flat line, clipping, too few beats, implausible intervals, noise). If the
quality is insufficient, no rhythm hints are given – record again with good electrode contact.

| Hint | Meaning |
|---|---|
| Irregular rhythm – pattern compatible with atrial fibrillation | beat intervals vary irregularly over the whole recording |
| Premature beats (n) | single beats come clearly too early, followed by a pause |
| Slow heart rate / Fast heart rate | mean heart rate below 50 or above 100 per minute |
| No rhythm abnormality detected | none of the above in this recording |

**Limits:** a single lead from hand electrodes is not a 12-lead ECG. Intervals (QRS, QT, PR) from NeuroKit2 are
uncertain with hand electrodes – compare them with the device values. Each beat’s boundaries are checked for
plausibility; if too few beats are plausible or the QRS widths vary too much, NeuroKit2 shows **no** intervals (“–”)
rather than a wrong number. Against hand-annotated reference data its QRS width is on average about 20 ms off. Heart rate variability from 30-s recordings is
only indicative. On the public PhysioNet databases the own engine found 99 % of the beats and recognised 95 % of the
atrial-fibrillation sections, but also flagged 16 % of non-AF sections – see [validation](validation.md). A hint is
a reason to show the recording to a doctor, not a result.

## 8. PDF report

![First page of a detailed report](images/en/report.png)

**Report (PDF) …** creates a report for the doctor (A4 landscape, true scale):

- **Detailed:** header with times, person, device, lead, device measurements and finding, automatic analysis, then the
  complete curve (30 s = 1 page, 5 min = 5 pages).
- **Compact:** one line and the first 10 s per recording – good for many recordings.
- **Trend:** charts and a table of the measurements over time; can also be appended to the other variants.
- Option for the detailed report: an extra page per recording with **median beat and rhythm plots**.
- Paper speed, gain and “invert” follow the setting in the main window; notes are printed in the header.

Stored analysis results and R-peak marks are included; can be switched off. Print at **100 % / actual size** – then
25 mm = 1 s and the calibration pulse is 10 mm = 1 mV.

## 9. Export

**Export …** writes a folder with the chosen formats, for the selected recordings, all in the list or the whole archive:

| Format | Content |
|---|---|
| Original | the device files unchanged (can be imported again) |
| CSV | time (s), raw value and voltage (mV); beat list `csv/<name>_beats.csv` |
| JSON | all metadata, device values, finding, `automatic_analysis` |
| EDF+ | for EDF viewers (e.g. EDFbrowser); analysis as annotations |
| WFDB | PhysioNet format; beats as annotation file `wfdb/<name>.qrs` |

The display filter can be applied (not to originals). Every export contains `LIESMICH.txt` and
`export_manifest.json` with program version and notices.

## 10. Settings and backups

| Setting | Meaning |
|---|---|
| Database backups kept | a backup is made on every start (folder `backups`); default 10, 0 = off |
| Language | system language, German or English (after restart) |
| Automatic analysis | analyse new recordings right after reading |
| Archive folder | shown for information, e.g. for your own backups |

## 11. Keyboard shortcuts

On macOS use Cmd instead of Ctrl.

| Key | Action |
|---|---|
| F1 | help |
| Ctrl+L | large ECG view on/off |
| Ctrl+T | trend |
| Ctrl+N | note for the selected recording |
| Ctrl+I | details on/off |
| Esc | remove caliper |
| Alt+← / Alt+→ | previous / next recording |
| Ctrl+P | report (PDF) |
| Ctrl+E | export |
| Shift/Ctrl + click | select several recordings |

## 12. Command line

```bash
uv run checkmate-pulsbit-ecg --help
uv run checkmate-pulsbit-ecg read --usb
uv run checkmate-pulsbit-ecg list
uv run checkmate-pulsbit-ecg export --all --out ~/Desktop/ecg-export
uv run checkmate-pulsbit-ecg report --all --variant trend --out ~/Desktop/trend.pdf --lang en
uv run checkmate-pulsbit-ecg analyze --all                     # all installed engines, only missing results
uv run checkmate-pulsbit-ecg analyze --all --engine neurokit2 --force
```

The built program checks itself with `--selftest` (imports, translations, help, analysis engines).

## 13. Questions and troubleshooting

| Problem | Solution |
|---|---|
| USB: program keeps waiting | USB mode on the device switched on? Cable connected directly (no hub)? After a finished session, switch USB mode on again. |
| USB on Windows: device not found | Windows only sees the device while **USB mode** is on. Then it appears in Device Manager → “Human Interface Devices” (no driver needed). If it does not appear at all, try another cable (some only charge) or another USB port. Another program (vendor software) may hold the device – close it. |
| Bluetooth: “turned off” on macOS | System Settings → Privacy & Security → Bluetooth: allow the app (or Terminal). |
| Bluetooth: device not found | Bluetooth on the device active? Vendor app on the phone disconnected? |
| Windows: SmartScreen warning | The program is not signed: “More info” → “Run anyway”. |
| macOS: “cannot be opened” | System Settings → Privacy & Security → **Open Anyway** (older macOS: right-click the app → **Open**), only once. |
| First analysis takes a while | NeuroKit2 loads its libraries on first use; later runs are fast. |
| No rhythm hints | The signal quality was insufficient (shown in the analysis line). Record again with steady contact. |
| Unusual length / “5-minute recording without cable” | Shown as a note only; the recording is still imported. |
| Where are my data? | See **Settings → Archive folder**. Copy this folder for your own backup. |

## 14. Development

See [AGENTS.md](../AGENTS.md), [TRANSLATING.md](../TRANSLATING.md) and [protocol/](../protocol/README.md).
Screenshots in this guide are made from synthetic data with `uv run python tools/make_screenshots.py`.
