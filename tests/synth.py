"""Künstliche Gerätedateien für Tests. Enthält absichtlich KEINE echten Aufnahmen (Gesundheitsdaten)."""

from __future__ import annotations

import struct

import numpy as np


def dlc_record(ts: str, hr: int = 70, user: int = 0, short_result: int = 0) -> bytes:
    y, mo, d, h, mi, s = int(ts[:4]), int(ts[4:6]), int(ts[6:8]), int(ts[8:10]), int(ts[10:12]), int(ts[12:14])
    r = bytearray(17)
    r[0:2] = y.to_bytes(2, "little")
    r[2:7] = bytes([mo, d, h, mi, s])
    r[7:9] = hr.to_bytes(2, "little")
    r[9] = short_result
    r[14] = 0xFF
    r[15] = user
    return bytes(r)


def ecg_file(hr: int = 70, result: int = 0, mode: int = 1, seconds: int = 30, seed: int = 0, extra: int = 0) -> bytes:
    """Wie das Gerät: ``seconds`` = Nenndauer (ein HR-Wert pro Sekunde); echte Dateien haben ``extra=1`` Sample mehr."""
    n = 250 * seconds + extra
    t = np.arange(n) / 250
    rng = np.random.default_rng(seed)
    beat = 60 / hr
    wave = 780 * np.exp(-(((t % beat) - 0.3) ** 2) / 0.0002) + rng.normal(0, 5, n)
    samples = wave.astype("<i2").tobytes()
    hrs = struct.pack(f"<{seconds}H", *([hr] * seconds))
    head = struct.pack("<HIHhHHHIBBH", len(hrs), len(samples), hr, 5, 90, 0, 400, result, mode, 0, 380)
    head += bytes(44 - len(head))
    return head + hrs + samples


def users_file() -> bytes:
    out = b""
    for i, name in enumerate("ABCD"):
        r = bytearray(27)
        r[0] = i + 1
        r[1] = ord(name)
        out += bytes(r)
    return out
