"""Dateiformate des Zielgeräts (Checkme Plus / Gerätetyp 53), am Gerät geprüft.

- ``1dlc.dat``: Liste aller Aufnahmen, 17-Byte-Einträge ohne Dateikopf (alle Benutzer, Byte 15 = Benutzer).
- ``usr.dat``: 4 Benutzerplätze à 27 Byte (Namen „A“–„D“).
- Wellenformdatei ``yyyyMMddHHmmss``: 44-Byte-Kopf, HR-Serie, int16-LE-Samples, 250 Hz.
Belege: analyse-ekg docs/04 §2/§3a, docs/05 §6–§10.
"""

from __future__ import annotations

import datetime as _dt
import struct
from dataclasses import dataclass, field

import numpy as np

LIST_FILE = "1dlc.dat"
USERS_FILE = "usr.dat"

SAMPLE_RATE_HZ = 250
MV_PER_LSB = 4033 / 3145632  # = 1/779.97
DLC_RECORD_LEN = 17
USER_RECORD_LEN = 27
ECG_HEADER_LEN = 44
DEVICE_CAPACITY = 100  # laut Bedienungsanleitung
# Am Gerät einstellbare Aufnahmedauer (Angabe des Eigentümers, Gerätemenü); 300 s nur mit Kabel-Elektroden.
ALLOWED_DURATIONS_S = (30, 60, 300)
CABLE_ONLY_DURATIONS_S = (300,)

# Benutzerbyte 15 im Listeneintrag
USER_SLOT_SINGLE = 0
USER_SLOT_NAMES = {0: None, 1: "A", 2: "B"}


class FormatError(ValueError):
    pass


# --------------------------------------------------------------------------- Listeneintrag


@dataclass(frozen=True)
class DlcRecord:
    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int
    hr: int
    short_result: int  # Byte 9: 0 = ok, 1 bei „Poor Signal“ beobachtet (H24)
    user_slot: int  # Byte 15: 0 Einzelbetrieb, 1 = A, 2 = B
    raw: bytes

    @property
    def record_name(self) -> str:
        return f"{self.year:04d}{self.month:02d}{self.day:02d}{self.hour:02d}{self.minute:02d}{self.second:02d}"

    @property
    def recorded_at(self) -> _dt.datetime:
        """Geräte-Ortszeit ohne Zeitzone."""
        return _dt.datetime(self.year, self.month, self.day, self.hour, self.minute, self.second)


def parse_dlc_record(raw: bytes) -> DlcRecord:
    if len(raw) != DLC_RECORD_LEN:
        raise FormatError(f"Listeneintrag hat {len(raw)} statt 17 Bytes")
    year = int.from_bytes(raw[0:2], "little")
    return DlcRecord(
        year=year,
        month=raw[2],
        day=raw[3],
        hour=raw[4],
        minute=raw[5],
        second=raw[6],
        hr=int.from_bytes(raw[7:9], "little"),
        short_result=raw[9],
        user_slot=raw[15],
        raw=bytes(raw),
    )


def parse_dlc_list(data: bytes) -> list[DlcRecord]:
    if len(data) % DLC_RECORD_LEN:
        raise FormatError(f"{LIST_FILE}: Länge {len(data)} ist kein Vielfaches von 17")
    return [parse_dlc_record(data[i : i + DLC_RECORD_LEN]) for i in range(0, len(data), DLC_RECORD_LEN)]


# --------------------------------------------------------------------------- Benutzerplätze


@dataclass(frozen=True)
class UserSlot:
    slot_id: int
    name: str
    raw: bytes


def parse_users(data: bytes) -> list[UserSlot]:
    if len(data) % USER_RECORD_LEN:
        raise FormatError(f"{USERS_FILE}: Länge {len(data)} ist kein Vielfaches von 27")
    out = []
    for i in range(0, len(data), USER_RECORD_LEN):
        r = data[i : i + USER_RECORD_LEN]
        name = r[1:17].split(b"\x00", 1)[0].decode("utf-8", "replace").strip()
        out.append(UserSlot(slot_id=r[0], name=name, raw=bytes(r)))
    return out


# --------------------------------------------------------------------------- Messart / Befund


@dataclass(frozen=True)
class MeasureMode:
    code: int
    electrodes: str  # "internal" | "cable" | "unknown"
    placement: str  # englischer Schlüssel, Übersetzung in der Oberfläche
    lead: str  # "Lead I" | "Lead II" | "Chest Lead" | "?"


MEASURE_MODES: dict[int, MeasureMode] = {
    1: MeasureMode(1, "internal", "hand-hand", "Lead I"),
    2: MeasureMode(2, "internal", "left knee + right thumb", "Lead II"),
    5: MeasureMode(5, "internal", "abdomen + right thumb", "Lead II"),
    6: MeasureMode(6, "internal", "below left chest + right thumb", "Chest Lead"),
    3: MeasureMode(3, "cable", "both wrists", "Lead I"),
    4: MeasureMode(4, "cable", "chest", "Lead II"),
}


def measure_mode(code: int) -> MeasureMode:
    return MEASURE_MODES.get(code, MeasureMode(code, "unknown", "unknown", "?"))


POOR_SIGNAL = 0xFFFFFFFF

# Bitmaske nach ExEcgDiagnosis (docs/04 §3a); Schlüssel englisch, Texte = App-Texte.
DIAGNOSIS_BITS: list[tuple[int, str, str]] = [
    (0x001, "fast_hr", "Fast Heart Rate"),
    (0x002, "slow_hr", "Slow Heart Rate"),
    (0x004, "irregular", "Irregular ECG Rhythm"),
    (0x008, "pvcs", "Possible ventricular premature beats"),
    (0x010, "heart_pause", "Possible heart pause"),
    (0x020, "afib", "Possible Atrial fibrillation"),
    (0x040, "wide_qrs", "Wide QRS duration"),
    (0x080, "prolonged_qtc", "QTc is prolonged"),
    (0x100, "short_qtc", "QTc is short"),
    (0x200, "st_elevation", "ST segment elevation"),
    (0x400, "st_depression", "ST segment depression"),
]


@dataclass(frozen=True)
class DeviceDiagnosis:
    value: int

    @property
    def poor_signal(self) -> bool:
        return self.value == POOR_SIGNAL

    @property
    def regular(self) -> bool:
        return self.value == 0

    @property
    def flags(self) -> list[str]:
        if self.poor_signal:
            return ["poor_signal"]
        if self.regular:
            return ["regular"]
        return [key for bit, key, _ in DIAGNOSIS_BITS if self.value & bit]

    @property
    def texts(self) -> list[str]:
        if self.poor_signal:
            return ["Unable to analyze (Poor Signal)"]
        if self.regular:
            return ["Regular ECG Rhythm"]
        return [text for bit, _, text in DIAGNOSIS_BITS if self.value & bit]


# --------------------------------------------------------------------------- Wellenformdatei


@dataclass(frozen=True)
class EcgFile:
    hrs_data_size: int
    wave_data_size: int
    hr: int
    st_mv: float
    qrs_ms: int
    pvcs: int
    qtc_ms: int
    diagnosis: DeviceDiagnosis
    measure_mode: MeasureMode
    filter_mode: int
    qt_ms: int
    hr_series: tuple[int, ...]
    samples: np.ndarray = field(repr=False)  # int16, roh
    raw: bytes = field(repr=False)

    sample_rate_hz: int = SAMPLE_RATE_HZ

    @property
    def duration_s(self) -> float:
        """Tatsächliche Dauer aus der Samplezahl (z. B. 7501 / 250 = 30,004 s)."""
        return len(self.samples) / self.sample_rate_hz

    @property
    def nominal_duration_s(self) -> int:
        """Vom Gerät angegebene Dauer: ein HR-Wert (u16) pro Sekunde → hrsDataSize / 2 (docs/04 §3a)."""
        return self.hrs_data_size // 2

    def plausibility_warnings(self) -> list[str]:
        """Hinweise auf ungewöhnliche Dateien. Die Aufnahme bleibt trotzdem gültig und wird importiert."""
        w = []
        nominal = self.nominal_duration_s
        if nominal not in ALLOWED_DURATIONS_S:
            w.append(f"unusual_duration:{nominal}s")
        if abs(self.duration_s - nominal) > 1.0:
            w.append(f"duration_mismatch:{self.duration_s:.3f}s_vs_{nominal}s")
        if nominal in CABLE_ONLY_DURATIONS_S and self.measure_mode.electrodes != "cable":
            w.append(f"long_recording_without_cable:mode_{self.measure_mode.code}")
        return w

    @property
    def millivolts(self) -> np.ndarray:
        return self.samples.astype(np.float64) * MV_PER_LSB


_HEADER = struct.Struct("<HIHhHHHIBBH")  # 24 Byte, Rest bis 44 nicht belegt


def parse_ecg_file(data: bytes) -> EcgFile:
    if len(data) < ECG_HEADER_LEN:
        raise FormatError(f"Wellenformdatei zu kurz ({len(data)} B)")
    hrs, wave, hr, st, qrs, pvcs, qtc, result, mode, filt, qt = _HEADER.unpack_from(data, 0)
    expected = ECG_HEADER_LEN + hrs + wave
    if expected != len(data):
        raise FormatError(f"Wellenformdatei: 44 + {hrs} + {wave} = {expected} ≠ {len(data)} Bytes")
    if hrs % 2 or wave % 2:
        raise FormatError("Wellenformdatei: ungerade Blockgröße")
    hr_series = struct.unpack_from(f"<{hrs // 2}H", data, ECG_HEADER_LEN)
    samples = np.frombuffer(data, dtype="<i2", count=wave // 2, offset=ECG_HEADER_LEN + hrs).astype(np.int16)
    return EcgFile(
        hrs_data_size=hrs,
        wave_data_size=wave,
        hr=hr,
        st_mv=st / 100.0,
        qrs_ms=qrs,
        pvcs=pvcs,
        qtc_ms=qtc,
        diagnosis=DeviceDiagnosis(result),
        measure_mode=measure_mode(mode),
        filter_mode=filt,
        qt_ms=qt,
        hr_series=tuple(hr_series),
        samples=samples,
        raw=bytes(data),
    )
