"""Configuración de EmoScope.

Los valores se leen de variables de entorno con prefijo ``EMOSCOPE_`` o de un
archivo ``.env`` local. El modo ``demo`` no descarga modelos y es el valor por
defecto para pruebas y CI; ``transformers`` requiere el extra ``ml``.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración tipada de la aplicación."""

    app_name: str = "EmoScope"
    environment: str = "development"
    model_mode: Literal["demo", "transformers"] = "demo"

    emotion_model_id: str = "pysentimiento/robertuito-emotion-analysis"
    sentiment_model_id: str = "pysentimiento/robertuito-sentiment-analysis"
    model_version: str = "demo-lexicon-0.1"

    urgent_emotion_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    urgent_sentiment_threshold: float = Field(default=0.70, ge=0.0, le=1.0)

    max_text_length: int = Field(default=2000, ge=1, le=10000)
    max_batch_rows: int = Field(default=500, ge=1, le=5000)
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    database_path: str = "data/emoscope.sqlite3"
    redact_pii: bool = True
    retention_days: int = Field(default=90, ge=1, le=3650)

    email_enabled: bool = False
    resend_api_key: str = ""
    email_from: str = "EmoScope <no-reply@javierhenao.com>"
    email_reply_to: str = "soporte@javierhenao.com"
    email_hourly_limit: int = Field(default=20, ge=1, le=500)
    email_retention_days: int = Field(default=30, ge=1, le=365)
    public_base_url: str = "http://127.0.0.1:8000"

    model_config = SettingsConfigDict(
        env_prefix="EMOSCOPE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("model_mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in {"demo", "transformers"}:
            raise ValueError("model_mode debe ser 'demo' o 'transformers'")
        return value

    @field_validator("emotion_model_id", "sentiment_model_id", "app_name")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El valor no puede estar vacío")
        return value.strip()

    @field_validator("email_from", "email_reply_to")
    @classmethod
    def validate_email_address(cls, value: str) -> str:
        """Valida una dirección simple o un remitente con nombre visible."""
        cleaned = value.strip()
        if "@" not in cleaned:
            raise ValueError("Debe ser una dirección de correo")
        return cleaned

    @field_validator("public_base_url")
    @classmethod
    def validate_public_base_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("public_base_url debe iniciar con http:// o https://")
        return cleaned

    @property
    def email_configured(self) -> bool:
        """Indica si el envío real está habilitado y tiene credencial."""
        return self.email_enabled and bool(self.resend_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la configuración cacheada del proceso."""
    return Settings()


def clear_settings_cache() -> None:
    """Utilidad para pruebas que cambian variables de entorno."""
    get_settings.cache_clear()
