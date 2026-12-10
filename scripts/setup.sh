#!/usr/bin/env bash
# Einrichtung für macOS/Linux: uv (falls nötig), Python 3.12, Abhängigkeiten inkl. Oberfläche, Tests.
# Setup for macOS/Linux: uv (if missing), Python 3.12, dependencies incl. GUI, tests.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    brew install uv
  else
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi

uv --version
uv sync --extra gui --extra analysis
uv run pytest -q

echo
echo "Fertig / Done. Start: uv run checkmate-pulsbit-ecg-gui"
