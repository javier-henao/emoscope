"""Contratos públicos de la API de EmoScope.

Los modelos Pydantic son la fuente del contrato OpenAPI. Cualquier cambio en
campos, tipos o límites debe reflejarse en la versión del contrato y en
``docs/CONTRATO_API.md``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    """Entrada de una predicción individual."""

    text: str = Field(
        min_length=1,
        max_length=2000,
        description=(
            "Comentario de cliente en español. Se rechaza con 422 si otro idioma "
            "se detecta con claridad."
        ),
        examples=["Llevo 40 minutos en la fila y nadie atiende la caja."],
    )
    id: str | None = Field(
        default=None,
        max_length=64,
        description="Identificador opcional para idempotencia y trazabilidad.",
        examples=["ticket-1042"],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "text": "Llevo 40 minutos en la fila y nadie atiende la caja.",
                "id": "ticket-1042",
            }
        }
    )


class PredictionResponse(BaseModel):
    """Salida estable del contrato de inferencia."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    text: str
    sentiment: str
    sentiment_label: str
    sentiment_score: float = Field(ge=0.0, le=1.0)
    emotion: str
    emotion_label: str
    emotion_score: float = Field(ge=0.0, le=1.0)
    urgent: bool
    urgency_reason: str
    model_version: str


class HealthResponse(BaseModel):
    """Estado operativo para monitoreo y para la UI."""

    status: Literal["ok", "degraded"]
    app: str
    version: str
    contract_version: str
    model_mode: str
    model_loaded: bool
    models: list[str]
    commercial_use: bool


class StatsResponse(BaseModel):
    """Agregados del historial local."""

    total: int = Field(ge=0)
    urgent: int = Field(ge=0)
    by_emotion: dict[str, int]
    by_sentiment: dict[str, int]


class ErrorResponse(BaseModel):
    """Forma documentada de los errores de la API."""

    detail: str
    code: str | None = None


# Compatibilidad con la primera versión de la API.
AnalysisResponse = PredictionResponse


class ExperimentRun(BaseModel):
    """Un run comparable del experimento MLflow."""

    run: str
    emotion_threshold: float
    sentiment_threshold: float
    urgent_recall: float
    urgent_precision: float
    urgent_f1: float
    sentiment_macro_f1: float
    emotion_macro_f1: float
    latency_p95_ms: float
    run_id: str | None = None


class CandidateDecision(BaseModel):
    """Candidato elegido y su justificación."""

    run_name: str
    run_id: str
    thresholds: dict[str, float]
    metrics: dict[str, float]
    meets_urgent_recall: bool
    justification: str
    model_version: str | None = None


class ExperimentsResponse(BaseModel):
    """Evidencia de experimentos expuesta a la UI por HTTP."""

    runs: list[ExperimentRun]
    candidate: CandidateDecision | None = None
