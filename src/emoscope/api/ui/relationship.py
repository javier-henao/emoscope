"""Página «Radar de Relación» para el jefe de experiencia.

Router aislado: lee el historial con métodos públicos del servicio. La única
escritura es la carga de encuestas NPS, que analiza los comentarios con el mismo
caso de uso del lote normal y guarda la nota en una tabla lateral propia. El
simulador y el filtro de periodo funcionan con formularios GET, sin JavaScript.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from emoscope.api.errors import ApiError, payload_too_large
from emoscope.api.ui.common import render, service, valid_csrf
from emoscope.csv_ingest import CsvRow, CsvValidationError
from emoscope.insights import NpsClass, build_report, classify_nps
from emoscope.insights.alerts import detect_spike
from emoscope.insights.nps_survey import (
    compare_survey,
    parse_survey_csv,
    survey_analysis_id,
)
from emoscope.insights.relationship import TrendPoint, value_at_risk
from emoscope.repository import StoredAnalysis

router = APIRouter()

DEFAULT_CUSTOMER_VALUE = 1_200_000
DEFAULT_CHURN_PERCENT = 30
DEFAULT_REACH = 1
MAX_CUSTOMER_VALUE = 1_000_000_000_000
MAX_REACH = 1_000

PERIODS: dict[str, tuple[str, int | None]] = {
    "7": ("7 días", 7),
    "30": ("30 días", 30),
    "90": ("90 días", 90),
    "todo": ("Todo", None),
}
DEFAULT_PERIOD = "todo"

GAUGE_CX, GAUGE_CY, GAUGE_R = 100.0, 100.0, 80.0
TREND_W, TREND_H, TREND_PAD = 320.0, 140.0, 18.0


@dataclass(frozen=True)
class Assumptions:
    customer_value: int
    churn_percent: int
    reach: int
    adjusted: bool


def _int_param(request: Request, name: str, default: int, low: int, high: int) -> tuple[int, bool]:
    """Lee un entero de la query; si no es válido usa el valor por defecto."""
    raw = request.query_params.get(name)
    if raw is None or not raw.strip():
        return default, False
    cleaned = raw.strip().replace(".", "").replace(",", "").replace(" ", "").lstrip("$")
    try:
        value = int(cleaned)
    except ValueError:
        return default, True
    if not low <= value <= high:
        return min(max(value, low), high), True
    return value, False


def _assumptions(request: Request) -> Assumptions:
    value, a = _int_param(request, "valor", DEFAULT_CUSTOMER_VALUE, 0, MAX_CUSTOMER_VALUE)
    churn, b = _int_param(request, "fuga", DEFAULT_CHURN_PERCENT, 0, 100)
    reach, c = _int_param(request, "alcance", DEFAULT_REACH, 1, MAX_REACH)
    return Assumptions(value, churn, reach, adjusted=a or b or c)


def money(amount: float) -> str:
    """Formato de moneda con separador de miles en punto: $ 1.234.567."""
    return "$ " + f"{round(amount):,}".replace(",", ".")


def _gauge(index: int) -> dict[str, float]:
    """Geometría del velocímetro semicircular para un índice de -100 a 100."""
    fraction = (max(min(index, 100), -100) + 100) / 200
    theta = math.pi * (1 - fraction)
    return {
        "fill": round(fraction * 100, 2),
        "x": round(GAUGE_CX + GAUGE_R * math.cos(theta), 2),
        "y": round(GAUGE_CY - GAUGE_R * math.sin(theta), 2),
    }


def _trend_chart(points: Sequence[TrendPoint]) -> dict[str, object]:
    """Coordenadas SVG de la tendencia diaria del índice."""
    if not points:
        return {"points": [], "path": "", "area": "", "zero": TREND_H / 2}
    inner_w = TREND_W - 2 * TREND_PAD
    inner_h = TREND_H - 2 * TREND_PAD
    step = inner_w / (len(points) - 1) if len(points) > 1 else 0.0
    coords = []
    for i, point in enumerate(points):
        x = TREND_PAD + (step * i if len(points) > 1 else inner_w / 2)
        y = TREND_PAD + (100 - point.index) / 200 * inner_h
        coords.append({"x": round(x, 2), "y": round(y, 2), "point": point})
    zero = TREND_PAD + inner_h / 2
    path = " ".join(f"{'M' if i == 0 else 'L'}{c['x']},{c['y']}" for i, c in enumerate(coords))
    area = f"{path} L{coords[-1]['x']},{zero} L{coords[0]['x']},{zero} Z"
    return {"points": coords, "path": path, "area": area, "zero": round(zero, 2)}


@dataclass(frozen=True)
class PeriodWindow:
    key: str
    label: str
    days: int | None
    previous_index: int | None
    previous_total: int
    current_index: int = 0
    current_margin: float = 0.0
    previous_margin: float = 0.0

    @property
    def delta(self) -> int | None:
        return None if self.previous_index is None else self.current_index - self.previous_index

    @property
    def significant(self) -> bool:
        """El cambio supera el margen de error combinado de ambos periodos (95%)."""
        if self.delta is None:
            return False
        combined = math.sqrt(self.current_margin**2 + self.previous_margin**2)
        return abs(self.delta) > combined


def resolve_period(value: str | None) -> str:
    key = (value or "").strip().lower()
    return key if key in PERIODS else DEFAULT_PERIOD


def _created(stored: StoredAnalysis) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(stored.created_at)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def split_period(
    history: Sequence[StoredAnalysis],
    days: int | None,
    *,
    now: datetime | None = None,
) -> tuple[list[StoredAnalysis], list[StoredAnalysis]]:
    """Separa el periodo actual y el periodo anterior de igual duración."""
    if days is None:
        return list(history), []
    now = now or datetime.now(UTC)
    start = now - timedelta(days=days)
    previous_start = start - timedelta(days=days)
    current: list[StoredAnalysis] = []
    previous: list[StoredAnalysis] = []
    for stored in history:
        created = _created(stored)
        if created is None:
            continue
        if created >= start:
            current.append(stored)
        elif created >= previous_start:
            previous.append(stored)
    return current, previous


def _deliveries(request: Request, history: Sequence[StoredAnalysis]):
    ids = [
        stored.analysis.id
        for stored in history
        if classify_nps(stored.analysis) is NpsClass.DETRACTOR
    ]
    return service(request).email_deliveries_for(ids)


def _render_page(
    request: Request,
    *,
    status_code: int = 200,
    survey_error: str | None = None,
) -> HTMLResponse:
    period_key = resolve_period(request.query_params.get("periodo"))
    period_label, days = PERIODS[period_key]
    history = list(service(request).iter_export_history())
    current_history, previous_history = split_period(history, days)
    report = build_report(current_history, _deliveries(request, current_history))
    previous_report = build_report(previous_history) if previous_history else None
    period = PeriodWindow(
        key=period_key,
        label=period_label,
        days=days,
        previous_index=previous_report.index if previous_report else None,
        previous_total=previous_report.total if previous_report else 0,
        current_index=report.index,
        current_margin=report.index_margin,
        previous_margin=previous_report.index_margin if previous_report else 0.0,
    )

    scores = service(request).nps_scores()
    survey = compare_survey(current_history, scores)

    assumptions = _assumptions(request)
    risk = value_at_risk(
        detractors=report.detractors,
        open_detractors=report.closed_loop.open,
        customer_value=assumptions.customer_value,
        churn_rate=assumptions.churn_percent / 100,
        reach=assumptions.reach,
    )
    return render(
        request,
        "relationship.html",
        active_page="relationship",
        status_code=status_code,
        report=report,
        period=period,
        periods=[(key, label) for key, (label, _) in PERIODS.items()],
        has_history=bool(history),
        spike=detect_spike(history),
        survey=survey,
        survey_error=survey_error,
        survey_saved=request.query_params.get("encuesta"),
        gauge=_gauge(report.index),
        trend_chart=_trend_chart(report.trend),
        trend_size={"w": TREND_W, "h": TREND_H, "pad": TREND_PAD},
        assumptions=assumptions,
        risk=risk,
        risk_amount=money(risk.amount_at_risk),
        risk_unattended=money(risk.amount_unattended),
        customer_value_text=money(assumptions.customer_value),
    )


@router.get("/relacionamiento", response_class=HTMLResponse, include_in_schema=False)
def relationship_page(request: Request) -> HTMLResponse:
    """Radar de Relación: proxy de recomendación, segmentos, ciclo cerrado y valor en riesgo."""
    return _render_page(request)


@router.post("/relacionamiento/encuesta", response_class=HTMLResponse, include_in_schema=False)
async def upload_survey(
    request: Request,
    file: Annotated[UploadFile, File()],
    csrf_token: Annotated[str, Form()] = "",
) -> Response:
    """Carga una encuesta ``id,text,nps``: analiza cada comentario y guarda su nota."""
    if not valid_csrf(request, csrf_token):
        return _render_page(
            request,
            status_code=403,
            survey_error="La sesión del formulario expiró. Recarga la página e inténtalo de nuevo.",
        )
    settings = request.app.state.settings
    try:
        data = await file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise payload_too_large(settings.max_upload_bytes)
        survey_rows = parse_survey_csv(
            data,
            max_rows=settings.max_batch_rows,
            max_text_length=settings.max_text_length,
        )
        # El id de la encuesta puede ser PII. Se analiza con un id opaco para
        # no sobrescribir análisis normales y no persistir el identificador.
        analysis_rows = [
            CsvRow(
                id=survey_analysis_id(survey.row.id),
                text=survey.row.text,
            )
            for survey in survey_rows
        ]
        results = service(request).analyze_rows(analysis_rows)
        service(request).save_nps_scores(
            {survey_analysis_id(survey.row.id): survey.score for survey in survey_rows}
        )
    except (CsvValidationError, ValueError) as exc:
        return _render_page(request, status_code=400, survey_error=str(exc))
    except ApiError as exc:
        return _render_page(request, status_code=exc.status_code, survey_error=exc.detail)
    return RedirectResponse(
        url=f"/relacionamiento?encuesta={len(results)}#nps-real", status_code=303
    )
