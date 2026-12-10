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


def ecg_mv(rr_s, fs: float = 250.0, noise_mv: float = 0.02, amp: float = 1.0, invert: bool = False, seed: int = 0,
           p_wave: bool = True, start_s: float = 0.4, tail_s: float = 0.6):
    """Künstliches EKG in mV mit P, QRS, T aus einer RR-Folge (s). Gibt (Signal, wahre R-Zacken-Indizes) zurück."""
    rng = np.random.default_rng(seed)
    r_times = start_s + np.concatenate([[0.0], np.cumsum(rr_s)])
    n = int((r_times[-1] + tail_s) * fs)
    t = np.arange(n) / fs
    x = np.zeros(n)

    def g(center, width, height):
        return height * np.exp(-((t - center) ** 2) / (2 * width**2))

    for r in r_times:
        if p_wave:
            x += g(r - 0.16, 0.02, 0.12)
        x += g(r - 0.03, 0.008, -0.12) + g(r, 0.010, 1.0) + g(r + 0.03, 0.008, -0.25)
        x += g(r + 0.28, 0.045, 0.30)
    x *= amp * (-1 if invert else 1)
    x += 0.1 * np.sin(2 * np.pi * 0.25 * t) + rng.normal(0, noise_mv, n)
    return x, np.round(r_times * fs).astype(int)


def device_file(mv, hr: int, result: int = 0, mode: int = 1, qrs: int = 90, qt: int = 380, qtc: int = 400,
                st_cmv: int = 5, pvcs: int = 0) -> bytes:
    """Gerätedatei (44-Byte-Header, HR-Serie, int16) aus einem Signal in mV; Nenndauer = volle Sekunden + 1 Sample."""
    from checkmate_pulsbit_ecg.device.formats import MV_PER_LSB

    mv = np.asarray(mv, dtype=float)
    seconds = (len(mv) - 1) // 250
    raw = np.clip(np.round(mv / MV_PER_LSB), -32768, 32767).astype("<i2")
    hrs = struct.pack(f"<{seconds}H", *([hr] * seconds))
    head = struct.pack("<HIHhHHHIBBH", len(hrs), raw.nbytes, hr, st_cmv, qrs, pvcs, qtc, result, mode, 0, qt)
    head += bytes(44 - len(head))
    return head + hrs + raw.tobytes()
