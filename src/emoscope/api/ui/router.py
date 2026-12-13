"""Páginas server-side de EmoScope."""

from __future__ import annotations

import csv
import json
import os
import uuid
from typing import Annotated
from urllib.parse import quote, urlparse

from fastapi import APIRouter, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse

from emoscope.api.contracts import CandidateDecision, ExperimentRun
from emoscope.api.errors import ApiError, payload_too_large
from emoscope.api.ui.common import (
    BASE_DIR,
    PAGE_SIZE,
    chart_context,
    email_service,
    order_key,
    pagination_context,
    parse_page,
    render,
    render_404,
    resolve_filter,
    resolve_order,
    service,
    valid_csrf,
)
from emoscope.csv_ingest import (
    CsvRow,
    CsvValidationError,
    parse_csv,
    parse_pasted_comments,
)
from emoscope.emailer import (
    EmailNotConfigured,
    EmailProviderError,
    EmailRateLimited,
    EmailValidationError,
)
from emoscope.history_export import (
    content_disposition,
    default_export_filename,
    iter_history_csv,
    resolve_export_filter,
    sanitize_filename,
)

router = APIRouter()

CLEAR_SCOPES = {"all", "reviewed"}


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=303)


def _analysis_url(analysis_id: str) -> str:
    return f"/analisis/{quote(analysis_id, safe='')}"


def _history_url(*, page: int = 1, filtro: str = "todos", orden: str = "recientes") -> str:
    return f"/historial?page={page}&filtro={filtro}&orden={orden}"


def _normalize_clear_scope(value: str | None) -> str:
    scope = (value or "").strip().lower()
    return scope if scope in CLEAR_SCOPES else "all"


def _clear_count(request: Request, scope: str) -> int:
    current = service(request)
    stats = current.stats()
    if scope == "reviewed":
        return max(stats.total - current.stats(reviewed=False).total, 0)
    return stats.total


def _render_clear_confirmation(
    request: Request,
    scope: str,
    *,
    status_code: int = 200,
    error: str | None = None,
) -> HTMLResponse:
    return render(
        request,
        "confirm_clear.html",
        active_page="history",
        status_code=status_code,
        clear_scope=scope,
        clear_count=_clear_count(request, scope),
        error=error,
    )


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


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard(request: Request) -> HTMLResponse:
    """Resumen general sin mezclar formularios ni la cola completa."""
    current = service(request)
    stats = current.stats()
    priority = current.recent_page(
        page=1,
        page_size=5,
        urgent=True,
        reviewed=False,
        order="priority",
    )
    recent = current.recent_page(page=1, page_size=5, order="recent")
    return render(
        request,
        "dashboard.html",
        active_page="dashboard",
        priority=priority.items,
        recent=recent.items,
        charts=chart_context(stats),
    )


@router.get("/analizar", response_class=HTMLResponse, include_in_schema=False)
def analyze_page(request: Request) -> HTMLResponse:
    return render(request, "analyze.html", active_page="analyze")


@router.post("/analyze", response_class=HTMLResponse, include_in_schema=False)
@router.post("/analizar", response_class=HTMLResponse, include_in_schema=False)
def analyze_form(request: Request, text: Annotated[str, Form()]) -> Response:
    """Procesa un comentario y redirige al detalle (POST/redirect/GET)."""
    try:
        result = service(request).analyze_text(text)
    except ValueError as exc:
        return render(
            request,
            "analyze.html",
            active_page="analyze",
            status_code=400,
            error=str(exc),
            form_text=text,
        )
    return _redirect(_analysis_url(result.id))


@router.post("/batch", response_class=HTMLResponse, include_in_schema=False)
async def batch_form(request: Request, file: Annotated[UploadFile, File()]) -> Response:
    try:
        rows = await _rows_from_upload(file, request)
        results = service(request).analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        return render(
            request,
            "analyze.html",
            active_page="analyze",
            status_code=400,
            error=str(exc),
        )
    except ApiError as exc:
        return render(
            request,
            "analyze.html",
            active_page="analyze",
            status_code=exc.status_code,
            error=exc.detail,
        )
    return _redirect(f"/historial?history=batch&n={len(results)}&orden=recientes")


@router.post("/paste", response_class=HTMLResponse, include_in_schema=False)
def paste_form(request: Request, comments: Annotated[str, Form()]) -> Response:
    settings = request.app.state.settings
    try:
        rows = parse_pasted_comments(
            comments,
            max_rows=settings.max_batch_rows,
            max_text_length=settings.max_text_length,
        )
        results = service(request).analyze_rows(rows)
    except (CsvValidationError, ValueError) as exc:
        return render(
            request,
            "analyze.html",
            active_page="analyze",
            status_code=400,
            error=str(exc),
            form_comments=comments,
        )
    except ApiError as exc:
        return render(
            request,
            "analyze.html",
            active_page="analyze",
            status_code=exc.status_code,
            error=exc.detail,
            form_comments=comments,
        )
    return _redirect(f"/historial?history=paste&n={len(results)}&orden=recientes")


@router.get("/historial", response_class=HTMLResponse, include_in_schema=False)
def history(request: Request) -> HTMLResponse:
    current = service(request)
    selected = resolve_filter(request.query_params.get("filtro"))
    orden = order_key(request.query_params.get("orden"))
    page = current.recent_page(
        page=parse_page(request.query_params.get("page")),
        page_size=PAGE_SIZE,
        urgent=selected.urgent,
        reviewed=selected.reviewed,
        sentiment=selected.sentiment,
        order=resolve_order(orden),
    )
    pagination = pagination_context(
        page,
        base_path="/historial",
        filtro=selected.key,
        orden=orden,
    )
    return render(
        request,
        "history.html",
        active_page="history",
        page=page,
        pagination=pagination,
        filtro=selected.key,
        orden=orden,
        filters=current.filter_counts(),
        selected=selected,
    )


@router.get("/analisis/{analysis_id}", response_class=HTMLResponse, include_in_schema=False)
def analysis_detail(request: Request, analysis_id: str) -> HTMLResponse:
    stored = service(request).get_stored(analysis_id)
    if stored is None:
        return render_404(request)
    return render(
        request,
        "analysis_detail.html",
        active_page="history",
        stored=stored,
        analysis=stored.analysis,
        deliveries=service(request).email_deliveries(analysis_id),
    )


def _email_defaults(analysis, kind: str) -> tuple[str, str]:
    if kind == "reply":
        return (f"Respuesta a tu comentario #{analysis.id}", "")
    return (f"EmoScope · Informe del análisis #{analysis.id}", "")


@router.get(
    "/analisis/{analysis_id}/email",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def email_page(request: Request, analysis_id: str) -> HTMLResponse:
    stored = service(request).get_stored(analysis_id)
    if stored is None:
        return render_404(request)
    kind = "reply" if request.query_params.get("kind") == "reply" else "report"
    subject, message = _email_defaults(stored.analysis, kind)
    return render(
        request,
        "email_compose.html",
        active_page="history",
        stored=stored,
        analysis=stored.analysis,
        kind=kind,
        send_id=uuid.uuid4().hex,
        subject=subject,
        message="" if kind == "report" else message,
        recipient="",
        consent=False,
    )


@router.post(
    "/analisis/{analysis_id}/email",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def send_email(
    request: Request,
    analysis_id: str,
    recipient: Annotated[str, Form()] = "",
    subject: Annotated[str, Form()] = "",
    message: Annotated[str, Form()] = "",
    kind: Annotated[str, Form()] = "report",
    send_id: Annotated[str, Form()] = "",
    consent: Annotated[str, Form()] = "",
    csrf_token: Annotated[str, Form()] = "",
) -> Response:
    stored = service(request).get_stored(analysis_id)
    if stored is None:
        return render_404(request)
    kind = kind if kind in {"report", "reply"} else "report"

    def error_page(status_code: int, detail: str) -> HTMLResponse:
        return render(
            request,
            "email_compose.html",
            active_page="history",
            status_code=status_code,
            error=detail,
            stored=stored,
            analysis=stored.analysis,
            kind=kind,
            send_id=uuid.uuid4().hex,
            subject=subject,
            message=message,
            recipient=recipient,
            consent=bool(consent),
        )

    if not valid_csrf(request, csrf_token):
        return error_page(403, "La solicitud no es válida o expiró. Inténtalo de nuevo.")
    if kind == "reply" and consent not in {"1", "true", "on", "si", "sí"}:
        return error_page(400, "Confirma que tienes autorización para responder a este correo.")
    try:
        email_service(request).send(
            analysis=stored.analysis,
            kind=kind,
            recipient=recipient,
            subject=subject,
            message=message,
            idempotency_key=send_id,
        )
    except EmailNotConfigured as exc:
        return error_page(503, str(exc))
    except EmailRateLimited as exc:
        return error_page(429, str(exc))
    except EmailValidationError as exc:
        return error_page(400, str(exc))
    except EmailProviderError:
        return error_page(502, "Resend no pudo completar el envío. Inténtalo más tarde.")
    return _redirect(f"{_analysis_url(analysis_id)}?email=sent")


@router.post("/history/review", response_class=HTMLResponse, include_in_schema=False)
def review_history(
    request: Request,
    analysis_id: Annotated[str, Form()],
    reviewed: Annotated[str, Form()] = "1",
    return_to: Annotated[str, Form()] = "",
    csrf_token: Annotated[str, Form()] = "",
) -> Response:
    if not valid_csrf(request, csrf_token):
        return render(
            request,
            "error.html",
            active_page="history",
            status_code=403,
            error="La solicitud no es válida o expiró. Inténtalo de nuevo.",
        )
    target = reviewed.strip().lower() in {"1", "true", "si", "sí", "on"}
    if not service(request).set_reviewed(analysis_id, target):
        return render(
            request,
            "error.html",
            active_page="history",
            status_code=404,
            error="El análisis no existe o ya fue borrado.",
        )
    safe_return = (
        return_to
        if return_to.startswith("/") and not return_to.startswith("//")
        else "/?history=reviewed"
    )
    return _redirect(safe_return)


@router.get(
    "/history/clear/confirm",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def clear_history_confirm(
    request: Request,
    scope: Annotated[str, Query()] = "all",
) -> HTMLResponse:
    return _render_clear_confirmation(request, _normalize_clear_scope(scope))


@router.post("/history/clear", response_class=HTMLResponse, include_in_schema=False)
def clear_history(
    request: Request,
    csrf_token: Annotated[str, Form()] = "",
    scope: Annotated[str, Form()] = "all",
) -> Response:
    selected = (scope or "").strip().lower()
    if selected not in CLEAR_SCOPES:
        return _render_clear_confirmation(
            request,
            "all",
            status_code=400,
            error="La acción de borrado solicitada no es válida.",
        )
    if not valid_csrf(request, csrf_token):
        return _render_clear_confirmation(
            request,
            selected,
            status_code=403,
            error="La solicitud no es válida o expiró. Inténtalo de nuevo.",
        )
    if selected == "reviewed":
        service(request).clear_reviewed()
        location = "/?history=reviewed_cleared"
    else:
        service(request).clear_history()
        location = "/?history=cleared"
    response = _redirect(location)
    response.delete_cookie("emoscope_csrf", path="/")
    return response


@router.get("/history/export.csv", include_in_schema=False)
def export_history_csv(request: Request) -> Response:
    current = service(request)
    scope = request.query_params.get("scope", "filter").strip().lower()
    if scope == "all":
        records = current.iter_export_history()
        filter_key = "todos"
    else:
        selected = resolve_export_filter(
            request.query_params.get("filtro")
            or request.query_params.get("queue-filter")
            or request.query_params.get("filter")
        )
        records = current.iter_export_history(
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


def mlflow_ui_url() -> str | None:
    """Devuelve una URL http(s) válida para la UI de MLflow, o None."""
    raw = os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5050").strip().rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return raw


def mlflow_run_url(base: str | None, experiment_id: str | None, run_id: str | None) -> str | None:
    """Construye el enlace directo al run original en la UI de MLflow."""
    if not base or not experiment_id or not run_id:
        return None
    normalized = base.rstrip("/")
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    experiment = experiment_id.strip()
    if not experiment.isdigit():
        return None
    return f"{normalized}/#/experiments/{experiment}/runs/{quote(run_id.strip(), safe='')}"


def _load_experiments() -> tuple[
    list[ExperimentRun],
    CandidateDecision | None,
    str | None,
    dict[str, str],
]:
    directory = BASE_DIR / "docs" / "experiments"
    comparison = directory / "comparison.csv"
    candidate_path = directory / "candidate.json"
    base = mlflow_ui_url()
    if not comparison.is_file():
        return [], None, base, {}
    with comparison.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    runs: list[ExperimentRun] = []
    run_links: dict[str, str] = {}
    for row in rows:
        run = ExperimentRun(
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
        runs.append(run)
        link = mlflow_run_url(base, row.get("experiment_id"), run.run_id)
        if link and run.run_id:
            run_links[run.run_id] = link
    candidate = None
    if candidate_path.is_file():
        candidate = CandidateDecision.model_validate(json.loads(candidate_path.read_text()))
    return runs, candidate, base, run_links


@router.get("/experimentos", response_class=HTMLResponse, include_in_schema=False)
def experiments_page(request: Request) -> HTMLResponse:
    runs, candidate, base, run_links = _load_experiments()
    return render(
        request,
        "experiments.html",
        active_page="experiments",
        runs=runs,
        candidate=candidate,
        mlflow_ui_url=base,
        run_links=run_links,
    )


@router.get("/modelo", response_class=HTMLResponse, include_in_schema=False)
def model_page(request: Request) -> HTMLResponse:
    return render(request, "model.html", active_page="model")


__all__ = ["router"]
