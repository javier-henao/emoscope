"""Errores de dominio y su traducción a HTTP."""

from __future__ import annotations

from fastapi import HTTPException

from emoscope.inference import AnalyzerUnavailable


class ApiError(HTTPException):
    """Error con un código estable para clientes y documentación."""

    def __init__(self, status_code: int, detail: str, code: str) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


def invalid_input(detail: str, *, legacy: bool = False) -> ApiError:
    """Construye un error de entrada con código estable."""
    code = "invalid_input"
    status_code = 400 if legacy else 422
    return ApiError(status_code, detail, code)


def payload_too_large(limit: int) -> ApiError:
    """Construye el error 413 para uploads fuera de límite."""
    return ApiError(
        413,
        f"El archivo supera el límite de {limit // (1024 * 1024)} MB.",
        "payload_too_large",
    )


def model_unavailable(detail: str) -> ApiError:
    """Construye el error 503 cuando el modelo no está disponible."""
    return ApiError(
        503,
        detail,
        "model_unavailable",
    )


__all__ = [
    "AnalyzerUnavailable",
    "ApiError",
    "invalid_input",
    "model_unavailable",
    "payload_too_large",
]
