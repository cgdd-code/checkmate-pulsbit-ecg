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
