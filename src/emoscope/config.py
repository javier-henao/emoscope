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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la configuración cacheada del proceso."""
    return Settings()


def clear_settings_cache() -> None:
    """Utilidad para pruebas que cambian variables de entorno."""
    get_settings.cache_clear()
