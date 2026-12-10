#!/usr/bin/env bash
# Baut das macOS-App-Bundle und ein DMG mit PyInstaller (ad-hoc signiert, nicht notarisiert).
# Builds the macOS app bundle and a DMG with PyInstaller (ad-hoc signed, not notarised).
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ "$(uname)" != "Darwin" ]]; then
  echo "Nur unter macOS / macOS only." >&2
  exit 1
fi

VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/checkmate_pulsbit_ecg/__init__.py)
APP_NAME=$(sed -n 's/^APP_NAME = "\(.*\)"/\1/p' src/checkmate_pulsbit_ecg/__init__.py)
ARCH=$(uname -m)
APP="dist/${APP_NAME}.app"
DMG="dist/checkmate-pulsbit-ecg-${VERSION}-macos-${ARCH}.dmg"

uv sync --extra gui --extra analysis
uv run --with "pyinstaller>=6.10" pyinstaller --noconfirm --clean \
  --distpath dist --workpath build/pyinstaller \
  packaging/checkmate-pulsbit-ecg.spec

# PyInstaller legt zusätzlich den nackten Ordner an; nur das Bundle wird gebraucht.
rm -rf "dist/${APP_NAME}"
codesign --verify --deep --strict "$APP"
"$APP/Contents/MacOS/${APP_NAME}" --selftest

# DMG mit Verknüpfung zu /Programme
STAGE=build/dmg
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "${APP_NAME} ${VERSION}" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
rm -rf "$STAGE"

echo
echo "App: $APP"
echo "DMG: $DMG"
