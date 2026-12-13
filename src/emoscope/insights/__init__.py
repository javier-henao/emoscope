"""Inteligencia de relacionamiento construida sobre el historial existente.

Este paquete no cambia la inferencia ni la regla de urgencia. Recibe análisis
ya guardados y los traduce a señales de negocio para el jefe de experiencia;
la capa de encuestas usa la tabla lateral `nps_scores` del repositorio.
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
