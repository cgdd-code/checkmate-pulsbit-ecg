# PyInstaller-Spezifikation für macOS (App-Bundle) und Windows (Programmordner mit EXE).
# Aufruf über scripts/build_macos.sh bzw. .github/workflows/release.yml.
# -*- mode: python -*-
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 (SPECPATH setzt PyInstaller)
PKG = ROOT / "src" / "checkmate_pulsbit_ecg"
INIT = (PKG / "__init__.py").read_text(encoding="utf-8")
VERSION = re.search(r'__version__ = "([^"]+)"', INIT).group(1)
APP_NAME = re.search(r'APP_NAME = "([^"]+)"', INIT).group(1)
DISCLAIMER = re.search(r'DISCLAIMER_EN = "([^"]+)"', INIT).group(1)
NOTICE = "Not affiliated with the owners of the trademarks “Checkme”, “Pulsebit” and “ViHealth”."
MAC = sys.platform == "darwin"
WIN = sys.platform == "win32"

# bleak wählt das Plattform-Backend erst zur Laufzeit; hidapi wird lazy importiert.
hidden = ["hid", *collect_submodules("checkmate_pulsbit_ecg")]
if MAC:
    hidden += collect_submodules("bleak.backends.corebluetooth")
if WIN:
    hidden += collect_submodules("bleak.backends.winrt") + collect_submodules("winrt")

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    # Übersetzungen liegen neben dem Paket (gui/app.py: I18N_DIR).
    # Lizenzhinweise der Fremdkomponenten (Über-Dialog verlinkt THIRD_PARTY_NOTICES.md)
    datas=[(str(PKG / "i18n" / "*.qm"), "checkmate_pulsbit_ecg/i18n"),
           (str(PKG / "gui" / "icon.png"), "checkmate_pulsbit_ecg/gui"),
           (str(ROOT / "docs" / "images" / "device.png"), "docs/images"),
           (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."), (str(ROOT / "LICENSE"), "."),
           *[(str(ROOT / "docs" / f), "docs") for f in ("GUIDE.md", "ANLEITUNG.md", "validation.md")],
           *[(str(d / "*.png"), f"docs/images/{d.name}") for d in sorted((ROOT / "docs" / "images").iterdir())
             if d.is_dir()],
           *copy_metadata("neurokit2")],
    hiddenimports=hidden,
    excludes=["tkinter", "pytest", "pyedflib", "wfdb", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

version_file = None
if WIN:
    from PyInstaller.utils.win32 import versioninfo as vi

    nums = tuple(int(x) for x in re.findall(r"\d+", VERSION)[:3]) + (0,)
    info = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=nums, prodvers=nums),
        kids=[
            vi.StringFileInfo([vi.StringTable("040904B0", [
                vi.StringStruct("ProductName", APP_NAME),
                vi.StringStruct("FileDescription", f"{APP_NAME} – {DISCLAIMER}"),
                vi.StringStruct("ProductVersion", VERSION),
                vi.StringStruct("FileVersion", VERSION),
                vi.StringStruct("LegalCopyright", f"GPL-3.0-or-later. {NOTICE}"),
                vi.StringStruct("OriginalFilename", f"{APP_NAME}.exe"),
            ])]),
            vi.VarFileInfo([vi.VarStruct("Translation", [0x0409, 1200])]),
        ],
    )
    version_file = str(Path(workpath) / "version_info.txt")  # noqa: F821 (workpath setzt PyInstaller)
    Path(version_file).write_text(str(info), encoding="utf-8")

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    console=False,
    argv_emulation=False,
    target_arch=None,  # Architektur der Build-Maschine
    codesign_identity=None,  # macOS: Ad-hoc-Signatur
    version=version_file,
    icon=str(ROOT / "packaging" / "icon.ico"),  # Windows: Icon der .exe (macOS: BUNDLE unten)
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_NAME)  # noqa: F821

if MAC:
    app = BUNDLE(  # noqa: F821
        coll,
        name=f"{APP_NAME}.app",
        icon=str(ROOT / "packaging" / "icon.icns"),
        bundle_identifier="io.github.cgdd-code.checkmate-pulsbit-ecg",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.utilities",
            # Ohne diesen Text beendet macOS die App beim ersten Bluetooth-Zugriff.
            "NSBluetoothAlwaysUsageDescription": (
                "Bluetooth is used to read ECG recordings from your Checkme Plus (read-only; "
                "the only write is setting the device clock after you confirm)."
            ),
            "NSHumanReadableCopyright": f"GPL-3.0-or-later. {DISCLAIMER} {NOTICE}",
        },
    )
