"""Datentypen der Analyse-Schnittstelle. Alles JSON-fähig, damit Ergebnisse versioniert gespeichert werden können."""

from __future__ import annotations

import datetime as _dt
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, runtime_checkable

import numpy as np

# Version des Ergebnisformats (nicht der Engines). Erhöhen, wenn sich to_dict() inkompatibel ändert.
RESULT_FORMAT = 1


@dataclass(frozen=True)
class AnalysisInput:
    """Unveränderte Aufnahme: Signal in mV, Abtastrate, dazu Gerätewerte zum Vergleich."""

    mv: np.ndarray
    fs: float
    measure_mode: int | None = None
    device: dict[str, Any] = field(default_factory=dict)  # hr, qrs_ms, qt_ms, qtc_ms, st_mv, pvcs

    @property
    def duration_s(self) -> float:
        return len(self.mv) / self.fs

    @classmethod
    def from_ecg(cls, e) -> "AnalysisInput":
        """Aus einer ``device.formats.EcgFile``."""
        return cls(
            mv=e.millivolts,
            fs=float(e.sample_rate_hz),
            measure_mode=e.measure_mode.code,
            device={"hr": e.hr, "qrs_ms": e.qrs_ms, "qt_ms": e.qt_ms, "qtc_ms": e.qtc_ms, "st_mv": e.st_mv,
                    "pvcs": e.pvcs},
        )


@dataclass
class Quality:
    ok: bool
    reasons: list[str] = field(default_factory=list)  # z. B. "flat_line", "noisy", "too_few_beats"
    score: float | None = None  # 0…1, engine-spezifisch


@dataclass
class Hint:
    """Ein Hinweis (keine Diagnose). ``code`` ist sprachneutral; der Text steht in gui/texts.py."""

    code: str
    confidence: float | None = None  # 0…1
    start_s: float | None = None
    end_s: float | None = None
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalysisResult:
    engine: str  # Schlüssel, z. B. "checkmate-basic"
    engine_name: str
    engine_version: str
    params: dict[str, Any]
    quality: Quality
    beats: list[int] = field(default_factory=list)  # Sample-Indizes der R-Zacken
    metrics: dict[str, float | int | None] = field(default_factory=dict)
    hints: list[Hint] = field(default_factory=list)
    waves: dict[str, list[int | None]] = field(default_factory=dict)  # optionale Wellengrenzen (P, QRS, T …)
    created_at: str = field(default_factory=lambda: _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"))
    format: int = RESULT_FORMAT

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AnalysisResult":
        d = dict(d)
        d["quality"] = Quality(**d.get("quality", {"ok": False}))
        d["hints"] = [Hint(**h) for h in d.get("hints", [])]
        known = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in known})


@runtime_checkable
class Engine(Protocol):
    key: str
    name: str
    version: str
    # Herkunft für den „Über“-Dialog und die Lizenzhinweise
    third_party: bool  # True = fremdes Projekt (Name, Lizenz, Urheber nennen)
    license: str
    copyright: str
    url: str
    citation: str

    def available(self) -> tuple[bool, str]:
        """(verfügbar, Begründung falls nicht)."""

    def analyze(self, inp: AnalysisInput) -> AnalysisResult: ...
