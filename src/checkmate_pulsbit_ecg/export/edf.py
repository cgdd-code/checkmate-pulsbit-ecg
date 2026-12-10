"""Minimaler EDF+-Schreiber (EDF+C, ein EKG-Kanal + Annotationskanal).

Spezifikation: https://www.edfplus.info/specs/edfplus.html
Datensätze à 1 s, wenn die Länge ein Vielfaches der Abtastrate ist. Sonst (Gerät: 30/60/300 s + 1 Sample) gleich große
Datensätze, deren Samplezahl die Gesamtlänge teilt und die ≤ 61440 Byte bleiben (Empfehlung der Spezifikation).
Nie Auffüllen mit Nullen: das wäre eine scheinbare Nulllinie. Die Digitalwerte sind die int16-Werte; physikalisch mV über den linearen Faktor.
"""

from __future__ import annotations

import datetime as _dt
import re

import numpy as np

ANN_BYTES_PER_RECORD = 512  # 256 „Samples“ à 2 Byte: Programmhinweis + Analyse-Hinweise je Engine
MAX_RECORD_BYTES = 61440
_MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def _field(value: str, width: int) -> bytes:
    b = value.encode("ascii", "replace")[:width]
    return b + b" " * (width - len(b))


def _num(x: float, width: int = 8) -> str:
    """Zahl in höchstens ``width`` Zeichen (EDF verlangt ASCII-Felder fester Breite)."""
    for prec in range(10, -1, -1):
        s = f"{x:.{prec}f}".rstrip("0").rstrip(".") if prec else f"{x:.0f}"
        if len(s) <= width:
            return s
    raise ValueError(f"{x} passt nicht in {width} Zeichen")


def record_samples(n: int, fs: int) -> int:
    """Samples pro Datensatz: fs, wenn es n teilt; sonst der größte Teiler von n, der in MAX_RECORD_BYTES passt.
    Ist dieser zu klein (Primzahl-Längen), ein einziger Datensatz (überschreitet dann nur die Empfehlung)."""
    if n <= 0:
        return 1
    if n % fs == 0:
        return fs
    limit = (MAX_RECORD_BYTES - ANN_BYTES_PER_RECORD) // 2
    if n <= limit:
        return n
    best = max((m for m in _divisors(n) if m <= limit), default=1)
    return best if best >= fs // 2 else n


def _divisors(n: int):
    i = 1
    while i * i <= n:
        if n % i == 0:
            yield i
            yield n // i
        i += 1


def _edf_token(s: str) -> str:
    s = re.sub(r"\s+", "_", s.strip())
    return s.encode("ascii", "replace").decode("ascii") or "X"


def write_edf(
    path,
    digital: np.ndarray,
    fs: int,
    mv_per_lsb: float,
    start: _dt.datetime,
    patient_name: str | None,
    equipment: str,
    label: str = "ECG",
    prefilter: str = "",
    annotations: list[tuple[float, str]] = (),
) -> None:
    digital = np.asarray(digital, dtype="<i2")
    per_rec = record_samples(len(digital), fs)
    n_rec = max(1, len(digital)) // per_rec
    rec_dur = _num(per_rec / fs)
    if abs(float(rec_dur) * fs - per_rec) > 1e-9:
        raise ValueError(f"Datensatzdauer {per_rec}/{fs} s nicht exakt darstellbar")
    data = np.zeros(n_rec * per_rec, dtype="<i2")
    data[: len(digital)] = digital

    dmin, dmax = -32768, 32767
    pmin, pmax = dmin * mv_per_lsb, dmax * mv_per_lsb
    # Ausgabe gerundet → Faktor aus den geschriebenen Feldern ist der gültige
    pmin_s, pmax_s = _num(pmin), _num(pmax)

    patient = f"X X X {_edf_token(patient_name) if patient_name else 'X'}"
    recording = f"Startdate {start.day:02d}-{_MONTHS[start.month - 1]}-{start.year} X X {_edf_token(equipment)}"
    ns = 2
    hdr = bytearray()
    hdr += _field("0", 8)
    hdr += _field(patient, 80)
    hdr += _field(recording, 80)
    hdr += _field(start.strftime("%d.%m.%y"), 8)
    hdr += _field(start.strftime("%H.%M.%S"), 8)
    hdr += _field(str(256 * (ns + 1)), 8)
    hdr += _field("EDF+C", 44)
    hdr += _field(str(n_rec), 8)
    hdr += _field(rec_dur, 8)
    hdr += _field(str(ns), 4)
    sigs = [
        dict(label=label, trans="", dim="mV", pmin=pmin_s, pmax=pmax_s, dmin=dmin, dmax=dmax, pre=prefilter, n=per_rec),
        dict(label="EDF Annotations", trans="", dim="", pmin="-1", pmax="1", dmin=-32768, dmax=32767, pre="",
             n=ANN_BYTES_PER_RECORD // 2),
    ]
    for key, w in [("label", 16), ("trans", 80), ("dim", 8), ("pmin", 8), ("pmax", 8),
                   ("dmin", 8), ("dmax", 8), ("pre", 80), ("n", 8)]:
        for s in sigs:
            hdr += _field(str(s[key]), w)
    for _ in sigs:
        hdr += _field("", 32)
    assert len(hdr) == 256 * (ns + 1)

    ann = list(annotations)
    with open(path, "wb") as f:
        f.write(hdr)
        for r in range(n_rec):
            f.write(data[r * per_rec : (r + 1) * per_rec].tobytes())
            tal = f"+{_num(r * per_rec / fs, 12)}\x14\x14\x00".encode("ascii")
            if r == 0:
                for onset, text in ann:
                    tal += f"+{onset:g}\x14{text}\x14\x00".encode("utf-8")
            if len(tal) > ANN_BYTES_PER_RECORD:
                raise ValueError("Annotationen passen nicht in den ersten Datensatz")
            f.write(tal + b"\x00" * (ANN_BYTES_PER_RECORD - len(tal)))
