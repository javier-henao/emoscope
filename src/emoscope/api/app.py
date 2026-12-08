"""Composición de la aplicación FastAPI de EmoScope.

La app se construye con dependencias inyectables para pruebas. En producción,
el analizador se carga una sola vez en el ``lifespan`` y se reutiliza en cada
request; si el modelo real no está disponible, ``/health`` queda degradado y
``/predict`` responde 503 en lugar de tumbar el proceso.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from emoscope.api.errors import AnalyzerUnavailable, ApiError
from emoscope.api.routes import router
from emoscope.config import Settings, get_settings
from emoscope.inference import TextAnalyzer, get_analyzer
from emoscope.repository import AnalysisRepository
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[3]
APP_VERSION = "0.2.0"
CONTRACT_VERSION = "v1"


def create_app(
    *,
    settings: Settings | None = None,
    analyzer: TextAnalyzer | None = None,
    repository: AnalysisRepository | None = None,
) -> FastAPI:
    """Construye la app con dependencias inyectables y ciclo de vida propio."""
    settings = settings or get_settings()
    owns_repository = repository is None
    analyzer = analyzer or get_analyzer(settings)
    repository = repository or AnalysisRepository(settings.database_path)
    service = EmoScopeService(analyzer=analyzer, repository=repository, settings=settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.model_loaded = False
        app.state.model_error = None
        loader = getattr(analyzer, "load", None)
        try:
            if callable(loader):
                loader()
            app.state.model_loaded = True
        except Exception as exc:  # pragma: no cover - depende de pesos/entorno
            app.state.model_error = str(exc)
        yield
        if owns_repository:
            repository.close()

    app = FastAPI(
        title=settings.app_name,
        version=APP_VERSION,
        description=(
            "Servicio de clasificación de sentimiento y emoción para priorizar "
            "comentarios de clientes en español."
        ),
        lifespan=lifespan,
        contact={"name": "Javier Henao"},
        license_info={"name": "MIT (código); pesos académicos/no comerciales"},
    )
    app.state.service = service
    app.state.settings = settings
    app.state.analyzer = analyzer
    app.state.repository = repository
    app.state.app_version = APP_VERSION
    app.state.contract_version = CONTRACT_VERSION

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:8501", "http://localhost:8501"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    @app.exception_handler(AnalyzerUnavailable)
    async def analyzer_error_handler(request: Request, exc: AnalyzerUnavailable) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc), "code": "model_unavailable"},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        message = errors[0].get("msg", "Entrada inválida") if errors else "Entrada inválida"
        return JSONResponse(
            status_code=422,
            content={"detail": f"Entrada inválida: {message}", "code": "invalid_input"},
        )

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    app.include_router(router)
    return app


app = create_app()
