"""Utilidades compartidas por las páginas de la UI."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict
from urllib.parse import urlencode

from fastapi import Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from emoscope.history_export import default_export_filename, resolve_export_filter
from emoscope.model_card import MODEL_CARDS, license_notice
from emoscope.repository import AnalysisPage, RepositoryStats
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[4]
TEMPLATES_DIR = BASE_DIR / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

CSRF_COOKIE = "emoscope_csrf"
CSRF_FIELD = "csrf_token"
CSRF_MAX_AGE = 600
PAGE_SIZE = 12
ORDERS = {"recientes": "recent", "prioridad": "priority"}
ORDER_LABELS = {"recientes": "Más recientes", "prioridad": "Prioridad"}


def _format_datetime(value: str | None) -> str:
    """Convierte el ISO UTC almacenado en una fecha legible en español."""
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    local = parsed.astimezone()
    months = (
        "ene",
        "feb",
        "mar",
        "abr",
        "may",
        "jun",
        "jul",
        "ago",
        "sep",
        "oct",
        "nov",
        "dic",
    )
    return f"{local.day} {months[local.month - 1]} {local.year}, {local:%H:%M}"


templates.env.filters["fecha"] = _format_datetime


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


SENTIMENT_ORDER = ("POS", "NEU", "NEG")
SENTIMENT_LABELS = {"POS": "Positivo", "NEU": "Neutro", "NEG": "Negativo"}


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


def service(request: Request) -> EmoScopeService:
    return request.app.state.service


def email_service(request: Request):
    return request.app.state.email_service


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(response: Response, token: str) -> None:
    """Asocia el token al navegador con cookie estricta de mismo sitio."""
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=CSRF_MAX_AGE,
        httponly=True,
        samesite="strict",
        path="/",
    )


def valid_csrf(request: Request, token: str) -> bool:
    stored = request.cookies.get(CSRF_COOKIE, "")
    return bool(stored and token) and secrets.compare_digest(stored, token)


def csrf_token_from_request(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE) or new_csrf_token()


def parse_page(value: str | None) -> int:
    try:
        return max(1, int(value or "1"))
    except ValueError:
        return 1


def resolve_filter(value: str | None):
    return resolve_export_filter(value)


def resolve_order(value: str | None) -> str:
    return "recent" if (value or "").strip().lower() == "recientes" else "priority"


def order_key(value: str | None) -> str:
    return "recientes" if resolve_order(value) == "recent" else "prioridad"


def pagination_context(
    page: AnalysisPage,
    *,
    base_path: str,
    filtro: str,
    orden: str,
) -> dict[str, object]:
    """Construye enlaces y números de página sin perder filtros."""

    def url_for(number: int) -> str:
        query = urlencode({"page": number, "filtro": filtro, "orden": orden})
        return f"{base_path}?{query}"

    numbers: list[int | None] = []
    if page.pages <= 7:
        numbers = list(range(1, page.pages + 1))
    else:
        candidates = sorted(
            {1, 2, page.page - 1, page.page, page.page + 1, page.pages - 1, page.pages}
        )
        previous = 0
        for number in candidates:
            if not 1 <= number <= page.pages:
                continue
            if previous and number - previous > 1:
                numbers.append(None)
            numbers.append(number)
            previous = number
    return {
        "page": page,
        "numbers": numbers,
        "first_url": url_for(1),
        "last_url": url_for(page.pages),
        "previous_url": url_for(page.page - 1) if page.has_previous else None,
        "next_url": url_for(page.page + 1) if page.has_next else None,
        "base_path": base_path,
        "filtro": filtro,
        "orden": orden,
    }


def flash_messages(request: Request) -> list[dict[str, str]]:
    """Convierte los códigos de la URL en mensajes visibles."""
    messages: list[dict[str, str]] = []
    history = request.query_params.get("history")
    if history == "cleared":
        messages.append(
            {"kind": "success", "text": "Historial borrado. Los contadores están en cero."}
        )
    elif history == "reviewed_cleared":
        messages.append(
            {
                "kind": "success",
                "text": "Análisis revisados borrados. Los pendientes se conservan.",
            }
        )
    elif history == "reviewed":
        messages.append({"kind": "success", "text": "Estado de revisión actualizado."})
    elif history in {"batch", "paste"}:
        count = request.query_params.get("n", "0")
        noun = "comentario" if count == "1" else "comentarios"
        messages.append(
            {
                "kind": "success",
                "text": f"Lote procesado: {count} {noun}. Se muestran los más recientes.",
            }
        )
    email = request.query_params.get("email")
    if email == "sent":
        messages.append(
            {"kind": "success", "text": "Correo enviado. Solo se guardó evidencia enmascarada."}
        )
    elif email == "duplicate":
        messages.append(
            {"kind": "info", "text": "Ese envío ya estaba registrado; no se envió dos veces."}
        )
    return messages


def context(
    request: Request,
    *,
    active_page: str,
    csrf_token: str | None = None,
    **extra: object,
) -> dict[str, object]:
    current_service = service(request)
    settings = request.app.state.settings
    stats = current_service.stats()
    pending_stats = current_service.stats(reviewed=False)
    token = csrf_token or csrf_token_from_request(request)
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
        "csrf_token": token,
        "csrf_field": CSRF_FIELD,
        "active_page": active_page,
        "email_configured": email_service(request).configured,
        "export_default_filename": default_export_filename(),
        "flash": flash_messages(request),
        **extra,
    }


def render(
    request: Request,
    template: str,
    *,
    active_page: str,
    status_code: int = 200,
    **extra: object,
) -> HTMLResponse:
    """Renderiza una página y renueva el token CSRF si hace falta."""
    token = csrf_token_from_request(request)
    response = templates.TemplateResponse(
        request=request,
        name=template,
        context=context(request, active_page=active_page, csrf_token=token, **extra),
        status_code=status_code,
    )
    set_csrf_cookie(response, token)
    return response


def render_404(request: Request) -> HTMLResponse:
    return render(
        request,
        "404.html",
        active_page="",
        status_code=404,
        error="La página o el análisis que buscas no existe.",
    )


__all__ = [
    "CSRF_FIELD",
    "ORDERS",
    "ORDER_LABELS",
    "PAGE_SIZE",
    "SENTIMENT_LABELS",
    "chart_context",
    "context",
    "csrf_token_from_request",
    "email_service",
    "flash_messages",
    "new_csrf_token",
    "order_key",
    "pagination_context",
    "parse_page",
    "render",
    "render_404",
    "resolve_filter",
    "resolve_order",
    "service",
    "set_csrf_cookie",
    "templates",
    "valid_csrf",
]
