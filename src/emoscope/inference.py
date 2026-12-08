"""Adaptadores de inferencia.

``DemoAnalyzer`` es determinista y no descarga nada; se usa en pruebas, CI y
demostraciones. ``TransformersAnalyzer`` carga los dos modelos de Hugging Face
solo cuando se activa el extra ``ml`` y el modo ``transformers``.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from emoscope.config import Settings
from emoscope.domain import Emotion, Sentiment


class AnalyzerUnavailable(RuntimeError):
    """El modo real no puede cargarse porque faltan dependencias o pesos."""


@dataclass(frozen=True)
class RawPrediction:
    sentiment: Sentiment
    sentiment_score: float
    emotion: Emotion
    emotion_score: float
    model_version: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "sentiment", Sentiment(self.sentiment))
        object.__setattr__(self, "emotion", Emotion(self.emotion))
        for name, value in (
            ("sentiment_score", self.sentiment_score),
            ("emotion_score", self.emotion_score),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} debe ser numérico")
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} debe estar entre 0 y 1")


class TextAnalyzer(Protocol):
    model_version: str

    def load(self) -> None: ...

    def predict(self, text: str) -> RawPrediction: ...


class DemoAnalyzer:
    """Analizador léxico para el MVP sin pesos ni GPU."""

    model_version = "demo-lexicon-0.1"

    _EMOTION_LEXICON: dict[Emotion, tuple[str, ...]] = {
        Emotion.ANGER: (
            "enoj",
            "furios",
            "molest",
            "pésim",
            "queja",
            "inaceptable",
            "harto",
            "nadie atiende",
        ),
        Emotion.DISGUST: ("asco", "repugn", "desagrad", "asqueros"),
        Emotion.FEAR: ("miedo", "preocup", "ansiedad", "insegur", "temor"),
        Emotion.JOY: ("gracias", "excelente", "feliz", "encant", "genial", "maravill"),
        Emotion.SADNESS: ("triste", "decepcion", "lament", "pena", "solo"),
        Emotion.SURPRISE: ("sorpres", "increíble", "no esperaba", "asombro"),
    }
    _POSITIVE = ("gracias", "excelente", "buen", "genial", "feliz", "encant", "amor", "maravill")
    _NEGATIVE = (
        "mal",
        "pésim",
        "enoj",
        "molest",
        "queja",
        "triste",
        "decepcion",
        "inaceptable",
        "asco",
        "miedo",
        "preocup",
        "nadie atiende",
        "no me gust",
        "no funciona",
    )

    def load(self) -> None:
        """El modo demo no descarga nada."""

    def predict(self, text: str) -> RawPrediction:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("El texto es obligatorio")
        normalized = text.lower().strip()

        emotion, emotion_score = self._pick_emotion(normalized)
        sentiment, sentiment_score = self._pick_sentiment(normalized)
        return RawPrediction(
            sentiment=sentiment,
            sentiment_score=sentiment_score,
            emotion=emotion,
            emotion_score=emotion_score,
            model_version=self.model_version,
        )

    @classmethod
    def _pick_emotion(cls, text: str) -> tuple[Emotion, float]:
        counts = {
            emotion: sum(1 for word in words if word in text)
            for emotion, words in cls._EMOTION_LEXICON.items()
        }
        best = max(counts, key=lambda emotion: counts[emotion])
        hits = counts[best]
        if hits == 0:
            return Emotion.OTHERS, 0.50
        return best, min(0.99, 0.55 + 0.08 * hits)

    @classmethod
    def _pick_sentiment(cls, text: str) -> tuple[Sentiment, float]:
        positive = sum(1 for word in cls._POSITIVE if word in text)
        negative = sum(1 for word in cls._NEGATIVE if word in text)
        if positive > negative:
            return Sentiment.POS, min(0.99, 0.55 + 0.07 * positive)
        if negative > positive:
            return Sentiment.NEG, min(0.99, 0.55 + 0.07 * negative)
        return Sentiment.NEU, 0.50


class TransformersAnalyzer:
    """Inferencia real con los modelos de pysentimiento en Hugging Face."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._emotion_pipeline: Callable[[str], object] | None = None
        self._sentiment_pipeline: Callable[[str], object] | None = None
        self.model_version = f"hf:{settings.emotion_model_id}+{settings.sentiment_model_id}"

    def _load(self) -> None:
        if importlib.util.find_spec("transformers") is None:
            raise AnalyzerUnavailable("Instala el extra de inferencia con `uv sync --extra ml`.")
        try:
            from transformers import pipeline

            self._emotion_pipeline = pipeline(
                "text-classification",
                model=self.settings.emotion_model_id,
                tokenizer=self.settings.emotion_model_id,
                device=-1,
            )
            self._sentiment_pipeline = pipeline(
                "text-classification",
                model=self.settings.sentiment_model_id,
                tokenizer=self.settings.sentiment_model_id,
                device=-1,
            )
        except AnalyzerUnavailable:
            raise
        except Exception as exc:  # pragma: no cover - depende de pesos/red
            raise AnalyzerUnavailable(f"No se pudieron cargar los modelos: {exc}") from exc

    def load(self) -> None:
        """Carga los dos pipelines una sola vez."""
        if self._emotion_pipeline is None or self._sentiment_pipeline is None:
            self._load()

    def predict(self, text: str) -> RawPrediction:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("El texto es obligatorio")
        emotion_pipeline = self._emotion_pipeline
        sentiment_pipeline = self._sentiment_pipeline
        if emotion_pipeline is None or sentiment_pipeline is None:
            raise AnalyzerUnavailable(
                "El modelo no está cargado. Revisa `/health` y el arranque del servicio."
            )
        try:
            emotion_raw = self._first(emotion_pipeline(text))
            sentiment_raw = self._first(sentiment_pipeline(text))
            return RawPrediction(
                sentiment=self._map_sentiment(sentiment_raw["label"]),
                sentiment_score=float(sentiment_raw["score"]),
                emotion=self._map_emotion(emotion_raw["label"]),
                emotion_score=float(emotion_raw["score"]),
                model_version=self.model_version,
            )
        except AnalyzerUnavailable:
            raise
        except Exception as exc:  # pragma: no cover - depende de pesos/red
            raise AnalyzerUnavailable(f"Fallo de inferencia: {exc}") from exc

    @staticmethod
    def _first(result):
        if isinstance(result, list):
            if not result:
                raise AnalyzerUnavailable("El pipeline no devolvió resultados.")
            return result[0]
        return result

    @staticmethod
    def _map_sentiment(label: str) -> Sentiment:
        normalized = label.strip().upper()
        mapping = {
            "POS": Sentiment.POS,
            "POSITIVE": Sentiment.POS,
            "NEU": Sentiment.NEU,
            "NEUTRAL": Sentiment.NEU,
            "NEG": Sentiment.NEG,
            "NEGATIVE": Sentiment.NEG,
            "LABEL_0": Sentiment.NEG,
            "LABEL_1": Sentiment.NEU,
            "LABEL_2": Sentiment.POS,
        }
        return mapping.get(normalized, Sentiment.NEU)

    @staticmethod
    def _map_emotion(label: str) -> Emotion:
        normalized = label.strip().lower()
        mapping = {
            "anger": Emotion.ANGER,
            "disgust": Emotion.DISGUST,
            "fear": Emotion.FEAR,
            "joy": Emotion.JOY,
            "sadness": Emotion.SADNESS,
            "surprise": Emotion.SURPRISE,
            "others": Emotion.OTHERS,
            "other": Emotion.OTHERS,
            "neutral": Emotion.OTHERS,
        }
        return mapping.get(normalized, Emotion.OTHERS)


def get_analyzer(settings: Settings) -> TextAnalyzer:
    """Selecciona demo o transformers sin descargar nada al importar."""
    if settings.model_mode == "demo":
        return DemoAnalyzer()
    if importlib.util.find_spec("transformers") is None:
        raise AnalyzerUnavailable("El modo transformers requiere `uv sync --extra ml`.")
    return TransformersAnalyzer(settings)
