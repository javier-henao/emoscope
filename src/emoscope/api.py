"""Aplicación FastAPI de EmoScope.

Expone una API JSON y una interfaz server-side mobile-first. La app se puede
crear con dependencias inyectadas para pruebas, sin descargar modelos.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

from emoscope.config import Settings, get_settings
from emoscope.csv_ingest import CsvValidationError, parse_csv
from emoscope.domain import Analysis
from emoscope.inference import TextAnalyzer, get_analyzer
from emoscope.model_card import MODEL_CARDS, license_notice
from emoscope.repository import AnalysisRepository
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[2]
APP_VERSION = "0.1.0"


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    id: str | None = Field(default=None, max_length=64)


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    text: str
    sentiment: str
    sentiment_label: str
    sentiment_score: float
    emotion: str
    emotion_label: str
    emotion_score: float
    urgent: bool
    urgency_reason: str
    model_version: str


def create_app(
    *,
    settings: Settings | None = None,
    analyzer: TextAnalyzer | None = None,
    repository: AnalysisRepository | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    analyzer = analyzer or get_analyzer(settings)
    repository = repository or AnalysisRepository(settings.database_path)
    service = EmoScopeService(analyzer=analyzer, repository=repository, settings=settings)

    app = FastAPI(
        title=settings.app_name,
        version=APP_VERSION,
        description="Clasificación de sentimiento y emoción para priorizar comentarios.",
    )
    app.state.service = service
    app.state.settings = settings
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

    def context(request: Request, **extra: object) -> dict[str, object]:
        return {
            "request": request,
            "app_name": settings.app_name,
            "model_mode": settings.model_mode,
            "model_cards": MODEL_CARDS,
            "license_notice": license_notice(),
            "stats": service.stats().to_dict(),
            "recent": service.recent(limit=12),
            **extra,
        }

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request, name="index.html", context=context(request)
        )

    @app.post("/analyze", response_class=HTMLResponse)
    def analyze_form(request: Request, text: Annotated[str, Form()]) -> HTMLResponse:
        try:
            result = service.analyze_text(text)
        except ValueError as exc:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context=context(request, error=str(exc)),
                status_code=400,
            )
        return templates.TemplateResponse(
            request=request, name="index.html", context=context(request, result=result)
        )

    @app.post("/batch", response_class=HTMLResponse)
    async def batch_form(request: Request, file: Annotated[UploadFile, File()]) -> HTMLResponse:
        try:
            data = await file.read()
            rows = parse_csv(
                data,
                max_rows=settings.max_batch_rows,
                max_text_length=settings.max_text_length,
            )
            results = service.analyze_rows(rows)
        except (CsvValidationError, ValueError) as exc:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context=context(request, error=str(exc)),
                status_code=400,
            )
        return templates.TemplateResponse(
            request=request, name="index.html", context=context(request, batch=results)
        )

    @app.post("/api/analyze", response_model=AnalysisResponse)
    def analyze_api(payload: AnalyzeRequest) -> AnalysisResponse:
        try:
            result: Analysis = service.analyze_text(payload.text, analysis_id=payload.id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return AnalysisResponse.model_validate(result)

    @app.post("/api/batch", response_model=list[AnalysisResponse])
    async def batch_api(file: Annotated[UploadFile, File()]) -> list[AnalysisResponse]:
        try:
            rows = parse_csv(
                await file.read(),
                max_rows=settings.max_batch_rows,
                max_text_length=settings.max_text_length,
            )
            results = service.analyze_rows(rows)
        except (CsvValidationError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return [AnalysisResponse.model_validate(result) for result in results]

    @app.get("/api/stats")
    def stats_api() -> dict[str, object]:
        return service.stats().to_dict()

    @app.get("/api/analyses", response_model=list[AnalysisResponse])
    def analyses_api(limit: int = 20) -> list[AnalysisResponse]:
        if not 1 <= limit <= 100:
            raise HTTPException(status_code=422, detail="limit debe estar entre 1 y 100")
        return [AnalysisResponse.model_validate(result) for result in service.recent(limit=limit)]

    @app.get("/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": APP_VERSION,
            "model_mode": settings.model_mode,
            "models": [card.model_id for card in MODEL_CARDS],
            "commercial_use": any(card.commercial_use for card in MODEL_CARDS),
        }

    return app


app = create_app()
