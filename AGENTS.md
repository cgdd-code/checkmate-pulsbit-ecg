# AGENTS.md

Guidance for coding agents (and humans) working in this repository.

## What this is

- **Checkmate Pulsbit ECG**: a desktop app (Python 3.12, PySide6/Qt) that reads single-lead ECGs from a **Checkme Plus**
  (USB device type 53 “Pulsebit EX”, BLE name `Pulsebit NNNN`) over USB-HID (`hidapi`) or BLE (`bleak`), archives them
  (SQLite + immutable originals), shows them on ECG paper, exports (original, CSV, JSON, EDF+, WFDB) and prints PDF reports.
- `protocol/` is the **stand-alone device documentation** (German detail docs `00`–`06`, bilingual READMEs, JSON schema,
  read-only hardware test scripts). Start with `protocol/README.md`. Product requirements (IDs `R-…`) are in
  `docs/requirements.de.md`.
- The **project website** (GitHub Pages, https://cgdd-code.github.io/checkmate-pulsbit-ecg/, EN + `de/`) is built
  from `site/index.template.html`; see “Project website” below. The repository is **public**.
- Only the Checkme Plus is in scope. Checkme Pro material in `protocol/` is static side analysis.

## Commands

```bash
uv sync --extra gui --extra analysis         # environment (.venv); analysis = NeuroKit2 (optional engine)
uv run pytest                               # all tests; GUI tests use QT_QPA_PLATFORM=offscreen only on Linux without a display
uv run checkmate-pulsbit-ecg-gui            # GUI
uv run checkmate-pulsbit-ecg --help         # CLI
uv run python tools/update_translations.py  # after changing UI strings: lupdate + lrelease
uv run python tools/make_site.py --check     # build the website into _site/ (git-ignored) and check links/placeholders
```

Optional test against real device files kept outside the repo:
`CHECKMATE_PULSBIT_ECG_TESTDATA=<folder with 1dlc.dat + recordings> uv run pytest`.

## Code map

| Module | Role |
|---|---|
| `protocol/` (package) | CRC-8, USB AC frames, BLE AA/55 frames + reassembly |
| `device/formats.py` | parsers: `1dlc.dat`, `usr.dat`, waveform file (44-byte header), measureMode, result bits, plausibility |
| `device/link.py`, `device/session.py` | `UsbLink`/`BleLink` with one async interface; one download session |
| `archive/store.py` | SQLite schema (v3), blob store (SHA-256), persons, assignment history, notes/symptoms, backups |
| `dsp/filters.py`, `dsp/beats.py` | switchable zero-phase filters, profiles; beat windows, median beat, RR series |
| `analysis/` | analysis plugin interface (`base.py`), engines `builtin.py` (own, scipy) and `neurokit.py` (optional), shared rhythm rules `rr.py`, `registry.py` |
| `export/` | exporter + own EDF+ and WFDB writers |
| `gui/` | Qt UI; `paper.py` (ECG paper, `Scale`, caliper mapping) and `plots.py` (median beat, rhythm, trend) draw in mm for screen **and** PDF (`report.py`); `trend.py`, `compare.py`, `help.py` |
| `site/` | project website template (EN/DE pairs `<t-en>`/`<t-de>`); `tools/make_site.py` builds `_site/`, `pages.yml` deploys it to GitHub Pages |
| `i18n/` | Qt `.ts` (source) and `.qm` (compiled) translations |

## Rules

- **Not a medical device.** Keep the disclaimer visible (first-start dialog, title/status bar, every report page and
  export). Automatic analyses are “hints”, never “diagnosis”.
- **Trademarks:** keep the no-affiliation notice (README, About dialog, exports, website). Do not use vendor logos.
- **Device safety:** only read commands. The single write command is setting the clock (BLE `PARA_SYNC`/`SetTIME`),
  and only after the user confirms. Never add delete/firmware/config commands.
- **USB session rule:** exactly one ping per activation, files back to back, heartbeat `0x06` (~1 s) in pauses,
  end with `0x04`. A second ping ends the session.
- **Health data:** never commit real recordings, archives or exports (`.gitignore` covers `*.dat`, `*.sqlite`,
  `work/`, `device_data/`, `Problemfall/`). Tests use `tests/synth.py`. Anonymise serial numbers, BLE/MAC addresses,
  measurements and recording times in docs. The repository is public: commit only as
  `cgdd-code <268169679+cgdd-code@users.noreply.github.com>` (set in the local git config), never with a real name,
  e-mail or host name.
- **No fixed recording length:** 30 s, 60 s, 5 min (5 min only with cable electrodes); samples = nominal × 250 + 1.
- **Translations:** source strings are English. `pyside6-lupdate` only finds literal `self.tr("…")` /
  `QCoreApplication.translate("Ctx", "…")` – not aliases and not calls inside f-strings. A test fails if the German
  translation is incomplete.
- **Windows:** keep paths with `pathlib`, no shell-specific code; `.gitattributes` keeps LF (CRLF for `.ps1`).
- **Analysis engines** produce hints, never diagnoses. A new engine implements the `Engine` protocol
  (`analysis/base.py`) and is listed in `analysis/registry.py`; it gets raw mV, filters internally and reports its
  parameters. Results are stored in the `analysis` table with engine name/version; change the version when results
  can change. Hint codes get texts in `gui/texts.py`. Third-party engines set `third_party`, `license`,
  `copyright`, `url`, `citation` (shown in the About dialog) and go into `THIRD_PARTY_NOTICES.md`. Re-check `tools/validate_engines.py` after detector changes.
- **User guide** (`docs/GUIDE.md`, `docs/ANLEITUNG.md`) is also the in-app help (F1, `gui/help.py`) and is
  packaged; keep image paths relative (`images/<lang>/…`, `images/device.png`). Icon and device drawing come from `packaging/icon.svg` and `docs/images/device.svg` via `tools/make_icons.py`. Regenerate screenshots with `tools/make_screenshots.py`
  (synthetic data only) after visible UI changes.
- **Releases:** a version tag `vX.Y.Z` builds the Windows ZIP on GitHub Actions (`release.yml`) and attaches it to
  the release; the macOS app is built locally with `scripts/build_macos.sh`. Both run `--selftest`. After uploading the macOS DMG, run `gh workflow run pages.yml` so the website links the new downloads
  (releases created with `GITHUB_TOKEN` do not trigger it).
- Original data are immutable; filters only create new arrays. Archive schema changes need a migration
  (`SCHEMA_VERSION` in `archive/store.py`).

## Project website (`site/`)

- **One template, two pages.** `site/index.template.html` holds HTML, CSS and the inline markup; every visible text
  is a pair `<t-en>…</t-en><t-de>…</t-de>` (also inside attributes such as `alt`, `title`, `content`).
  `tools/make_site.py` keeps one language per page and writes `_site/index.html` (en) and `_site/de/index.html` (de).
  The FAQ lives in `FAQ` in `tools/make_site.py` (HTML and `FAQPage` JSON-LD come from it). Always edit both
  languages; `--check` fails on leftover `<t-…>`/`{{…}}`, missing local files or not exactly one `h1`.
- **Placeholders** (`{{version}}`, `{{dl_win}}`, `{{dl_mac}}`, `{{img}}`, `{{guide}}`, `{{blob}}`, …) are filled by
  the generator. Download links point to the assets of the latest release (GitHub API), falling back to
  `releases/latest`; asset names must keep the patterns `*-windows-x64.zip` and `*-macos-arm64.dmg`.
- **Images** are copied from `docs/images/{en,de}` (screenshots from `tools/make_screenshots.py`, synthetic data
  only), `docs/images/device.png` and `gui/icon.png`. New screenshots used on the page need `width`/`height`, an
  `alt` text in both languages and `loading="lazy"` below the hero.
- **Three sections, keep their purpose and look:** `#features` (white; the program, with screenshots and download
  links), `#device` (cool grid background; protocol findings, verification, links to `protocol/` and
  `docs/validation.md`), `#fineprint` (paper tone; third-party components with thanks, experimental status,
  analysis even more experimental, vibe coding, no-affiliation notice, unsigned builds, FAQ).
- **Keep it in sync** with the facts it repeats: features (README), test count, validation figures
  (`docs/validation.md`), third-party list (`THIRD_PARTY_NOTICES.md`), start instructions for unsigned builds
  (README, release notes) and the data folder paths (GUIDE). Change the page in the same commit as the source.
- **SEO and privacy:** per-language `<title>`, description, canonical, `hreflang` (en, de, x-default), Open Graph,
  JSON-LD; `sitemap.xml`/`robots.txt` are generated. No external fonts, scripts, CDNs, analytics or cookies; no
  automatic language redirect.
- **Disclaimers stay prominent:** “not a medical device / hints, never diagnosis” in the hero, the fine print and the
  footer. No vendor logos.
- **Deployment:** `.github/workflows/pages.yml` runs on pushes to `site/**`, `docs/images/**`, `tools/make_site.py`,
  on published releases and by hand (`gh workflow run pages.yml`). A first deploy may fail with “Deployment failed,
  try again later” – re-run it. Check the live pages afterwards (`curl -sI` on both URLs and the download links).

## Protocol documentation conventions (`protocol/`)

- Docs are German, numbered `00`–`06`. Every fact has a citation: `[SRC-AND: file:line]` (ViHealth 2.75.71, jadx),
  `[SRC-WIN: exe | 0xVA]` (Checkme Browser Pro 2.5.0, radare2), `[HW-USB: date]` / `[HW-BLE: date]` (hardware).
  Unverified items are `[HYPOTHESE]` and listed in `05` §2; when proven, move them to “Geschlossen”.
- Disassembly/decompiled code is not ground truth for runtime values; confirm with a hardware capture.
- Document encryption but never bypass it. Never redistribute vendor binaries or decompiled code.
- To re-check citations, obtain the vendor apps yourself and regenerate a local, git-ignored `work/` folder
  (jadx, apktool, innoextract, radare2):

```bash
unzip -oq ViHealth_2.75.71_APKPure.xapk -d work/xapk
jadx -d work/vihealth_src --no-res work/xapk/com.viatom.vihealth.apk
innoextract -e -d work/windows_src checkme_browser_pro_setup_v2.5.0_signed.exe
r2 -q -e bin.cache=true -c 'aaa; s 0x462d10; pdf' "work/windows_src/app/Checkme Browser Pro.exe"
```

## Versioning

Semantic versioning, `0.x` while experimental. Version string in `src/checkmate_pulsbit_ecg/__init__.py` and
`pyproject.toml`; every notable change goes into `CHANGELOG.md`; releases are git tags `vX.Y.Z`.
