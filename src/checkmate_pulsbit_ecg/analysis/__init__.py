"""Automatische Analyse: Plugin-Schnittstelle und Engines (R-TEC-3, protocol/06 §5).

Ergebnisse sind **Hinweise, keine Diagnose**. Jede Engine bekommt die unveränderten Rohdaten in mV, filtert selbst und
gibt Name, Version und Parameter mit aus. Ergebnisse werden zusätzlich im Archiv gespeichert, nie statt der Rohdaten.
"""

from .base import AnalysisInput, AnalysisResult, Engine, Hint, Quality

__all__ = ["AnalysisInput", "AnalysisResult", "Engine", "Hint", "Quality"]
