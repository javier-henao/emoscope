"""Rutas JSON del contrato v1 y alias de compatibilidad."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Query, Request, UploadFile

from emoscope.api.contracts import (
    CandidateDecision,
    ErrorResponse,
    ExperimentRun,
    ExperimentsResponse,
    HealthResponse,
    PredictionResponse,
    PredictRequest,
    StatsResponse,
)
from emoscope.api.errors import ApiError, invalid_input, payload_too_large
from emoscope.csv_ingest import CsvRow, CsvValidationError, parse_csv
from emoscope.domain import Analysis
from emoscope.model_card import MODEL_CARDS
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[3]
router = APIRouter()


def _service(request: Request) -> EmoScopeService:
    return request.app.state.service


def _prediction(
    service: EmoScopeService, payload: PredictRequest, *, legacy: bool
) -> PredictionResponse:
    try:
        result: Analysis = service.analyze_text(payload.text, analysis_id=payload.id)
    except ValueError as exc:
        raise invalid_input(str(exc), legacy=legacy) from exc
    return PredictionResponse.model_validate(result)


async def _rows_from_upload(file: UploadFile, request: Request) -> list[CsvRow]:
    """Lee y valida el CSV, aplicando el límite de tamaño."""
    settings = request.app.state.settings
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise payload_too_large(settings.max_upload_bytes)
    return parse_csv(
        data,
        max_rows=settings.max_batch_rows,
        max_text_length=settings.max_text_length,
    )


@router.post(
    "/api/v1/predict",
    response_model=PredictionResponse,
    responses={
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["predict"],
    summary="Clasifica un comentario y decide su urgencia",
)
def predict_v1(payload: PredictRequest, request: Request) -> PredictionResponse:
    """Predicción individual del contrato v1."""
    return _prediction(_service(request), payload, legacy=False)


@router.post(
    "/predict",
    response_model=PredictionResponse,
    responses={
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["predict"],
    summary="Alias de compatibilidad de /api/v1/predict",
)
def predict_alias(payload: PredictRequest, request: Request) -> PredictionResponse:
    """Alias de conveniencia para clientes simples."""
    return _prediction(_service(request), payload, legacy=False)


@router.post(
    "/api/analyze",
    response_model=PredictionResponse,
    responses={
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["legacy"],
    deprecated=True,
    summary="Alias legado de /api/v1/predict (400 en validación de servicio)",
)
def analyze_legacy(payload: PredictRequest, request: Request) -> PredictionResponse:
    """Alias legado que conserva HTTP 400."""
    return _prediction(_service(request), payload, legacy=True)


@router.post(
    "/api/v1/predict/batch",
    response_model=list[PredictionResponse],
    responses={
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["predict"],
    summary="Clasifica un CSV id,text",
)
async def predict_batch_v1(
    request: Request, file: Annotated[UploadFile, File()]
) -> list[PredictionResponse]:
    """Procesa un lote CSV con el contrato v1."""
    service = _service(request)
    try:
        rows = await _rows_from_upload(file, request)
        results = service.analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        raise invalid_input(str(exc)) from exc
    return [PredictionResponse.model_validate(result) for result in results]


@router.post(
    "/api/batch",
    response_model=list[PredictionResponse],
    responses={
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["legacy"],
    deprecated=True,
    summary="Alias legado de /api/v1/predict/batch",
)
async def batch_legacy(
    request: Request, file: Annotated[UploadFile, File()]
) -> list[PredictionResponse]:
    """Alias legado del lote CSV."""
    service = _service(request)
    try:
        rows = await _rows_from_upload(file, request)
        results = service.analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        raise invalid_input(str(exc), legacy=True) from exc
    return [PredictionResponse.model_validate(result) for result in results]


@router.get("/api/v1/stats", response_model=StatsResponse, tags=["observability"])
def stats_v1(request: Request) -> StatsResponse:
    """Devuelve los agregados del historial."""
    return StatsResponse.model_validate(_service(request).stats().to_dict())


@router.get("/api/stats", response_model=StatsResponse, tags=["legacy"], deprecated=True)
def stats_legacy(request: Request) -> StatsResponse:
    """Alias legado de estadísticas."""
    return StatsResponse.model_validate(_service(request).stats().to_dict())


@router.get(
    "/api/v1/analyses",
    response_model=list[PredictionResponse],
    tags=["history"],
    summary="Historial reciente",
)
def analyses_v1(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100, description="Registros a devolver (1-100)."),
) -> list[PredictionResponse]:
    """Devuelve el historial reciente paginado."""
    return [
        PredictionResponse.model_validate(result)
        for result in _service(request).recent(limit=limit)
    ]


@router.get(
    "/api/analyses",
    response_model=list[PredictionResponse],
    tags=["legacy"],
    deprecated=True,
)
def analyses_legacy(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[PredictionResponse]:
    """Alias legado del historial."""
    return [
        PredictionResponse.model_validate(result)
        for result in _service(request).recent(limit=limit)
    ]


def _health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    loaded = bool(getattr(request.app.state, "model_loaded", False))
    models = (
        [settings.model_version]
        if settings.model_mode == "demo"
        else [card.model_id for card in MODEL_CARDS]
    )
    return HealthResponse(
        status="ok" if loaded else "degraded",
        app=settings.app_name,
        version=request.app.state.app_version,
        contract_version=request.app.state.contract_version,
        model_mode=settings.model_mode,
        model_loaded=loaded,
        models=models,
        commercial_use=any(card.commercial_use for card in MODEL_CARDS),
    )


@router.get(
    "/api/v1/experiments",
    response_model=ExperimentsResponse,
    tags=["experiments"],
    summary="Evidencia local de los runs MLflow",
)
def experiments() -> ExperimentsResponse:
    """Devuelve la comparación y el candidato para la UI."""
    directory = BASE_DIR / "docs" / "experiments"
    comparison = directory / "comparison.csv"
    candidate_path = directory / "candidate.json"
    if not comparison.is_file():
        raise ApiError(404, "Todavía no hay experimentos registrados.", "experiments_not_found")
    with comparison.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    runs = [
        ExperimentRun(
            run=row["run"],
            emotion_threshold=float(row["emotion_threshold"]),
            sentiment_threshold=float(row["sentiment_threshold"]),
            urgent_recall=float(row["urgent_recall"]),
            urgent_precision=float(row["urgent_precision"]),
            urgent_f1=float(row["urgent_f1"]),
            sentiment_macro_f1=float(row["sentiment_macro_f1"]),
            emotion_macro_f1=float(row["emotion_macro_f1"]),
            latency_p95_ms=float(row["latency_p95_ms"]),
            run_id=row.get("run_id"),
        )
        for row in rows
    ]
    candidate = None
    if candidate_path.is_file():
        candidate = CandidateDecision.model_validate(json.loads(candidate_path.read_text()))
    return ExperimentsResponse(runs=runs, candidate=candidate)


@router.get("/health", response_model=HealthResponse, tags=["observability"])
def health(request: Request) -> HealthResponse:
    """Estado operativo para monitoreo."""
    return _health(request)


@router.get("/api/v1/health", response_model=HealthResponse, tags=["observability"])
def health_v1(request: Request) -> HealthResponse:
    """Alias v1 del estado operativo."""
    return _health(request)
