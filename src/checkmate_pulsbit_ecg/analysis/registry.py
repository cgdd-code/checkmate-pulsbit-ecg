"""Verzeichnis der Analyse-Engines. Neue Engine: Klasse mit dem ``Engine``-Protokoll hier eintragen."""

from __future__ import annotations

from .base import AnalysisInput, AnalysisResult, Engine
from .builtin import BasicEngine


def engines() -> list[Engine]:
    """Alle bekannten Engines, auch nicht installierte (``available()`` sagt, warum)."""
    out: list[Engine] = [BasicEngine()]
    from .neurokit import NeuroKitEngine

    out.append(NeuroKitEngine())
    return out


def engine(key: str) -> Engine:
    for e in engines():
        if e.key == key:
            return e
    raise KeyError(key)


def available_engines() -> list[Engine]:
    return [e for e in engines() if e.available()[0]]


def run(key: str, inp: AnalysisInput) -> AnalysisResult:
    return engine(key).analyze(inp)
