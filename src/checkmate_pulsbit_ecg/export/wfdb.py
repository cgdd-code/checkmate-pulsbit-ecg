"""Minimaler WFDB-Schreiber (Format 16, ein Kanal): ``<name>.hea`` + ``<name>.dat``.

Spezifikation: https://physionet.org/physiotools/wag/header-5.htm, signal-5.htm
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

import numpy as np


def write_wfdb(
    directory: Path,
    record_name: str,
    digital: np.ndarray,
    fs: int,
    mv_per_lsb: float,
    start: _dt.datetime,
    description: str = "ECG",
    comments: list[str] = (),
) -> None:
    directory = Path(directory)
    d = np.asarray(digital, dtype="<i2")
    (directory / f"{record_name}.dat").write_bytes(d.tobytes())
    gain = 1.0 / mv_per_lsb
    checksum = int(d.astype(np.int64).sum()) & 0xFFFF
    if checksum >= 0x8000:
        checksum -= 0x10000
    init = int(d[0]) if len(d) else 0
    lines = [
        f"{record_name} 1 {fs} {len(d)} {start:%H:%M:%S} {start:%d/%m/%Y}",
        f"{record_name}.dat 16 {gain:.6f}(0)/mV 16 0 {init} {checksum} 0 {description}",
    ]
    lines += [f"# {c}" for c in comments]
    (directory / f"{record_name}.hea").write_text("\n".join(lines) + "\n", encoding="ascii", errors="replace")


def write_wfdb_annotations(directory: Path, record_name: str, extension: str, samples, code: int = 13) -> Path:
    """Annotationsdatei im MIT-Format (z. B. ``<record>.qrs``) für Schlagpositionen.

    Standardcode 13 = „Q“ (Schlag ohne Klassifikation): die Analyse findet Schläge, ordnet sie aber keiner
    Schlagart zu. Jeder Eintrag: 16 Bit (6 Bit Code, 10 Bit Abstand); größere Abstände über SKIP (59) + 32 Bit.
    """
    out = bytearray()
    last = 0
    for t in sorted(int(x) for x in samples):
        diff = t - last
        if diff > 1023:
            out += ((59 << 10)).to_bytes(2, "little")
            out += ((diff >> 16) & 0xFFFF).to_bytes(2, "little") + (diff & 0xFFFF).to_bytes(2, "little")
            diff = 0
        out += ((code << 10) | diff).to_bytes(2, "little")
        last = t
    out += b"\x00\x00"
    path = Path(directory) / f"{record_name}.{extension}"
    path.write_bytes(bytes(out))
    return path
