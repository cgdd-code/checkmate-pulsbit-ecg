"""Erzeugt Programm-Icon und Gerätebild aus den SVG-Quellen.

packaging/icon.svg  -> src/checkmate_pulsbit_ecg/gui/icon.png (Fenster-Icon), packaging/icon.ico (Windows),
                       packaging/icon.icns (macOS, nur auf macOS mit iconutil)
docs/images/device.svg -> docs/images/device.png (Hilfe im Programm; der Markdown-Viewer zeigt kein SVG)

Aufruf: uv run python tools/make_icons.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(svg: Path, width: int, height: int | None = None):
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    r = QSvgRenderer(str(svg))
    size = r.defaultSize()
    h = height or round(width * size.height() / size.width())
    img = QImage(QSize(width, h), QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    r.render(p)
    p.end()
    return img


def main() -> int:
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication(sys.argv[:1])  # noqa: F841 – nötig für Schriften/Rendering
    icon = ROOT / "packaging" / "icon.svg"
    render(icon, 256).save(str(ROOT / "src" / "checkmate_pulsbit_ecg" / "gui" / "icon.png"))
    render(icon, 256).save(str(ROOT / "packaging" / "icon.ico"))
    if sys.platform == "darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as td:
            iconset = Path(td) / "icon.iconset"
            iconset.mkdir()
            for s in (16, 32, 128, 256, 512):
                render(icon, s).save(str(iconset / f"icon_{s}x{s}.png"))
                render(icon, s * 2).save(str(iconset / f"icon_{s}x{s}@2x.png"))
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ROOT / "packaging" / "icon.icns")],
                           check=True)
    render(ROOT / "docs" / "images" / "device.svg", 480).save(str(ROOT / "docs" / "images" / "device.png"))
    for f in ("src/checkmate_pulsbit_ecg/gui/icon.png", "packaging/icon.ico", "packaging/icon.icns",
              "docs/images/device.png"):
        if (ROOT / f).exists():
            print(f, (ROOT / f).stat().st_size // 1024, "KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
