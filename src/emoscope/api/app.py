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
from emoscope.api.ui.relationship import router as relationship_router
from emoscope.api.ui.router import router as ui_router
from emoscope.config import Settings, get_settings
from emoscope.emailer import EmailSender, EmailService, NullEmailSender, ResendEmailSender
from emoscope.inference import TextAnalyzer, get_analyzer
from emoscope.repository import AnalysisRepository
from emoscope.service import EmoScopeService

BASE_DIR = Path(__file__).resolve().parents[3]
APP_VERSION = "0.2.0"
CONTRACT_VERSION = "v1"

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
DOCS_PATHS = ("/docs", "/redoc", "/docs/oauth2-redirect")
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'"
)


def _harden_response(response: Response, *, is_api: bool, is_docs: bool) -> Response:
    """Aplica cabeceras defensivas también a las respuestas tempranas."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    if not is_docs:
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    if is_api or response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-store"
    return response


def create_app(
    *,
    settings: Settings | None = None,
    analyzer: TextAnalyzer | None = None,
    repository: AnalysisRepository | None = None,
    email_sender: EmailSender | None = None,
) -> FastAPI:
    """Construye la app con dependencias inyectables y ciclo de vida propio."""
    settings = settings or get_settings()
    owns_repository = repository is None
    analyzer = analyzer or get_analyzer(settings)
    repository = repository or AnalysisRepository(settings.database_path)
    service = EmoScopeService(analyzer=analyzer, repository=repository, settings=settings)
    if email_sender is None:
        if settings.email_configured:
            email_sender = ResendEmailSender(
                api_key=settings.resend_api_key,
                from_address=settings.email_from,
                reply_to=settings.email_reply_to,
            )
        else:
            email_sender = NullEmailSender()
    email_service = EmailService(
        sender=email_sender,
        repository=repository,
        settings=settings,
    )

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
    app.state.email_service = email_service
    app.state.settings = settings
    app.state.analyzer = analyzer
    app.state.repository = repository
    app.state.app_version = APP_VERSION
    app.state.contract_version = CONTRACT_VERSION

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:8501", "http://localhost:8501"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Añade trazabilidad, límites y cabeceras defensivas a cada respuesta."""
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        path = request.url.path
        is_api = path.startswith("/api/")
        is_docs = path.startswith(DOCS_PATHS)

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                too_large = int(content_length) > settings.max_upload_bytes + 2 * 1024 * 1024
            except ValueError:
                too_large = False
            if too_large:
                response = JSONResponse(
                    status_code=413,
                    content={
                        "detail": "La solicitud supera el tamaño permitido.",
                        "code": "payload_too_large",
                    },
                    headers={"X-Request-ID": request_id},
                )
                return _harden_response(response, is_api=is_api, is_docs=is_docs)

        # Defensa en profundidad para formularios de la UI. La API queda fuera:
        # Streamlit la consume desde otro puerto y CORS restringe el origen.
        if request.method not in SAFE_METHODS and not is_api and not is_docs:
            origin = request.headers.get("origin")
            if origin:
                host = request.headers.get("host", "")
                allowed = {f"http://{host}", f"https://{host}"}
                if origin.rstrip("/") not in allowed:
                    response = JSONResponse(
                        status_code=403,
                        content={
                            "detail": "Origen no permitido para una acción de la interfaz.",
                            "code": "cross_origin",
                        },
                        headers={"X-Request-ID": request_id},
                    )
                    return _harden_response(response, is_api=is_api, is_docs=is_docs)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return _harden_response(response, is_api=is_api, is_docs=is_docs)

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
    app.include_router(ui_router)
    app.include_router(relationship_router)
    app.include_router(router)
    return app


app = create_app()
