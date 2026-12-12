"""Inteligencia de relacionamiento construida sobre el historial existente.

Este paquete es de solo lectura: no cambia la inferencia, la regla de urgencia
ni el esquema de SQLite. Recibe análisis ya guardados y los traduce a señales
de negocio para el jefe de experiencia.
"""

from emoscope.insights.relationship import (
    NpsClass,
    RelationshipReport,
    ValueAtRisk,
    build_report,
    classify_nps,
    value_at_risk,
)

__all__ = [
    "NpsClass",
    "RelationshipReport",
    "ValueAtRisk",
    "build_report",
    "classify_nps",
    "value_at_risk",
]
