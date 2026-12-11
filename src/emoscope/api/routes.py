"""Rutas HTTP de EmoScope: UI server-side y API contractual."""

from __future__ import annotations

import csv
import json
import secrets
from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import APIRouter, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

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
from emoscope.csv_ingest import (
    CsvRow,
    CsvValidationError,
    parse_csv,
    parse_pasted_comments,
)
from emoscope.domain import Analysis
from emoscope.history_export import (
    content_disposition,
    default_export_filename,
    iter_history_csv,
    resolve_export_filter,
    sanitize_filename,
)
from emoscope.model_card import MODEL_CARDS, license_notice
from emoscope.repository import RepositoryStats
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[3]
TEMPLATES_DIR = BASE_DIR / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter()

CSRF_COOKIE = "emoscope_csrf"
CSRF_FIELD = "csrf_token"
CSRF_MAX_AGE = 600
UI_QUEUE_LIMIT = 50
CLEAR_SCOPES = {"all", "reviewed"}


def _service(request: Request) -> EmoScopeService:
    return request.app.state.service


def _new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def _set_csrf_cookie(response: Response, token: str) -> None:
    """Asocia el token al navegador con cookie estricta de mismo sitio."""
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=CSRF_MAX_AGE,
        httponly=True,
        samesite="strict",
        path="/",
    )


def _valid_csrf(request: Request, token: str) -> bool:
    stored = request.cookies.get(CSRF_COOKIE, "")
    return bool(stored and token) and secrets.compare_digest(stored, token)


SENTIMENT_ORDER = ("POS", "NEU", "NEG")
SENTIMENT_LABELS = {"POS": "Positivo", "NEU": "Neutro", "NEG": "Negativo"}


class ChartSlice(TypedDict):
    """Cantidad y porcentaje de una categoría de la dona."""

    count: int
    percent: float


class ChartSegment(TypedDict):
    """Segmento etiquetado de la barra de sentimiento."""

    key: str
    label: str
    count: int
    percent: float


class ChartContext(TypedDict):
    """Datos de presentación de los gráficos del historial."""

    has_data: bool
    total: int
    urgent: ChartSlice
    normal: ChartSlice
    sentiment: list[ChartSegment]


def _percent(part: int, total: int) -> float:
    """Convierte un conteo en porcentaje seguro ante un total vacío."""
    return round(part / total * 100, 1) if total else 0.0


def _distribute_percentages(counts: list[int], total: int) -> list[float]:
    """Redondea una serie a un decimal ajustando el residual para sumar 100."""
    if total <= 0 or not any(counts):
        return [0.0 for _ in counts]
    percentages = [_percent(count, total) for count in counts]
    residual = round(100.0 - sum(percentages), 1)
    if residual:
        largest = max(range(len(counts)), key=lambda position: counts[position])
        percentages[largest] = round(percentages[largest] + residual, 1)
    return percentages


def chart_context(stats: RepositoryStats) -> ChartContext:
    """Deriva conteos y porcentajes para la dona y la barra de sentimiento."""
    total = stats.total
    urgent = stats.urgent
    normal = max(total - urgent, 0)
    sentiment_counts = [stats.by_sentiment.get(key, 0) for key in SENTIMENT_ORDER]
    sentiment_percentages = _distribute_percentages(sentiment_counts, total)
    sentiment: list[ChartSegment] = []
    for key, count, percent in zip(
        SENTIMENT_ORDER,
        sentiment_counts,
        sentiment_percentages,
        strict=True,
    ):
        sentiment.append(
            {
                "key": key,
                "label": SENTIMENT_LABELS[key],
                "count": count,
                "percent": percent,
            }
        )
    return {
        "has_data": total > 0,
        "total": total,
        "urgent": {"count": urgent, "percent": _percent(urgent, total)},
        "normal": {"count": normal, "percent": _percent(normal, total)},
        "sentiment": sentiment,
    }


def _context(request: Request, service: EmoScopeService, **extra: object) -> dict[str, object]:
    settings = request.app.state.settings
    stats = service.stats()
    pending_stats = service.stats(reviewed=False)
    return {
        "request": request,
        "app_name": settings.app_name,
        "model_mode": settings.model_mode,
        "model_cards": MODEL_CARDS,
        "license_notice": license_notice(),
        "stats": stats.to_dict(),
        "pending_stats": pending_stats.to_dict(),
        "reviewed_count": max(stats.total - pending_stats.total, 0),
        "charts": chart_context(stats),
        "recent": service.recent(limit=UI_QUEUE_LIMIT),
        "export_default_filename": default_export_filename(),
        **extra,
    }


def _render_dashboard(
    request: Request,
    service: EmoScopeService,
    *,
    status_code: int = 200,
    **extra: object,
) -> HTMLResponse:
    """Renderiza el tablero asegurando un token CSRF válido en cookie y formularios."""
    token = request.cookies.get(CSRF_COOKIE) or _new_csrf_token()
    context = _context(
        request,
        service,
        csrf_token=token,
        csrf_field=CSRF_FIELD,
        **extra,
    )
    response = templates.TemplateResponse(
        request=request,
        name="index.html",
        context=context,
        status_code=status_code,
    )
    _set_csrf_cookie(response, token)
    return response


def _normalize_clear_scope(value: str | None) -> str:
    """Normaliza el alcance de borrado; cualquier valor desconocido cae en todo."""
    scope = (value or "").strip().lower()
    return scope if scope in CLEAR_SCOPES else "all"


def _clear_count(service: EmoScopeService, scope: str) -> int:
    """Cuenta los registros que se eliminarían para el alcance solicitado."""
    stats = service.stats()
    if scope == "reviewed":
        return max(stats.total - service.stats(reviewed=False).total, 0)
    return stats.total


def _render_clear_confirmation(
    request: Request,
    service: EmoScopeService,
    scope: str,
    *,
    status_code: int = 200,
    error: str | None = None,
) -> HTMLResponse:
    """Renderiza la confirmación de borrado con un token CSRF nuevo."""
    token = _new_csrf_token()
    response = templates.TemplateResponse(
        request=request,
        name="confirm_clear.html",
        context=_context(
            request,
            service,
            csrf_token=token,
            csrf_field=CSRF_FIELD,
            clear_scope=scope,
            clear_count=_clear_count(service, scope),
            error=error,
        ),
        status_code=status_code,
    )
    _set_csrf_cookie(response, token)
    return response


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


# ---------------------------------------------------------------------------
# UI server-side (mobile-first, sin JavaScript obligatorio)
# ---------------------------------------------------------------------------


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request) -> HTMLResponse:
    """Renderiza el tablero principal."""
    service = _service(request)
    history = request.query_params.get("history")
    return _render_dashboard(
        request,
        service,
        history_cleared=history == "cleared",
        history_reviewed=history == "reviewed",
        history_reviewed_cleared=history == "reviewed_cleared",
    )


@router.get("/history/export.csv", include_in_schema=False)
def export_history_csv(request: Request) -> Response:
    """Descarga el historial filtrado o completo como CSV seguro para Excel."""
    service = _service(request)
    scope = request.query_params.get("scope", "filter").strip().lower()
    if scope == "all":
        records = service.iter_export_history()
        filter_key = "todos"
    else:
        selected = resolve_export_filter(
            request.query_params.get("queue-filter") or request.query_params.get("filter")
        )
        records = service.iter_export_history(
            urgent=selected.urgent,
            reviewed=selected.reviewed,
            sentiment=selected.sentiment,
        )
        filter_key = selected.key
    filename = sanitize_filename(
        request.query_params.get("filename"),
        default_export_filename(filter_key),
    )
    return StreamingResponse(
        iter_history_csv(records),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": content_disposition(filename),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/analyze", response_class=HTMLResponse, include_in_schema=False)
def analyze_form(request: Request, text: Annotated[str, Form()]) -> HTMLResponse:
    """Procesa el formulario de un comentario."""
    service = _service(request)
    try:
        result = service.analyze_text(text)
    except ValueError as exc:
        return _render_dashboard(request, service, status_code=400, error=str(exc))
    return _render_dashboard(request, service, result=result)


@router.post("/batch", response_class=HTMLResponse, include_in_schema=False)
async def batch_form(request: Request, file: Annotated[UploadFile, File()]) -> HTMLResponse:
    """Procesa el formulario de un lote CSV."""
    service = _service(request)
    try:
        rows = await _rows_from_upload(file, request)
        results = service.analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        return _render_dashboard(request, service, status_code=400, error=str(exc))
    except ApiError as exc:
        return _render_dashboard(request, service, status_code=exc.status_code, error=exc.detail)
    return _render_dashboard(request, service, batch=results)


@router.post("/paste", response_class=HTMLResponse, include_in_schema=False)
def paste_form(request: Request, comments: Annotated[str, Form()]) -> HTMLResponse:
    """Procesa varios comentarios pegados, uno por línea."""
    service = _service(request)
    settings = request.app.state.settings
    try:
        rows = parse_pasted_comments(
            comments,
            max_rows=settings.max_batch_rows,
            max_text_length=settings.max_text_length,
        )
        results = service.analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        return _render_dashboard(request, service, status_code=400, error=str(exc))
    except ApiError as exc:
        return _render_dashboard(request, service, status_code=exc.status_code, error=exc.detail)
    return _render_dashboard(request, service, batch=results)


@router.post("/history/review", response_class=HTMLResponse, include_in_schema=False)
def review_history(
    request: Request,
    analysis_id: Annotated[str, Form()],
    reviewed: Annotated[str, Form()] = "1",
    csrf_token: Annotated[str, Form()] = "",
) -> Response:
    """Marca o desmarca un análisis como revisado."""
    service = _service(request)
    if not _valid_csrf(request, csrf_token):
        return _render_dashboard(
            request,
            service,
            status_code=403,
            error="La solicitud no es válida o expiró. Inténtalo de nuevo.",
        )
    target = reviewed.strip().lower() in {"1", "true", "si", "sí", "on"}
    if not service.set_reviewed(analysis_id, target):
        return _render_dashboard(
            request,
            service,
            status_code=404,
            error="El análisis no existe o ya fue borrado.",
        )
    return RedirectResponse(url="/?history=reviewed", status_code=303)


@router.get(
    "/history/clear/confirm",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def clear_history_confirm(
    request: Request,
    scope: Annotated[str, Query()] = "all",
) -> HTMLResponse:
    """Muestra la confirmación del alcance de borrado solicitado."""
    service = _service(request)
    return _render_clear_confirmation(
        request,
        service,
        _normalize_clear_scope(scope),
    )


@router.post("/history/clear", response_class=HTMLResponse, include_in_schema=False)
def clear_history(
    request: Request,
    csrf_token: Annotated[str, Form()] = "",
    scope: Annotated[str, Form()] = "all",
) -> Response:
    """Borra revisados o todo el historial con POST y CSRF validados."""
    service = _service(request)
    selected = (scope or "").strip().lower()
    if selected not in CLEAR_SCOPES:
        return _render_clear_confirmation(
            request,
            service,
            "all",
            status_code=400,
            error="La acción de borrado solicitada no es válida.",
        )
    if not _valid_csrf(request, csrf_token):
        return _render_clear_confirmation(
            request,
            service,
            selected,
            status_code=403,
            error="La solicitud no es válida o expiró. Inténtalo de nuevo.",
        )
    if selected == "reviewed":
        service.clear_reviewed()
        location = "/?history=reviewed_cleared"
    else:
        service.clear_history()
        location = "/?history=cleared"
    response = RedirectResponse(url=location, status_code=303)
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


# ---------------------------------------------------------------------------
# API contractual
# ---------------------------------------------------------------------------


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
    return HealthResponse(
        status="ok" if loaded else "degraded",
        app=settings.app_name,
        version=request.app.state.app_version,
        contract_version=request.app.state.contract_version,
        model_mode=settings.model_mode,
        model_loaded=loaded,
        models=[card.model_id for card in MODEL_CARDS],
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
