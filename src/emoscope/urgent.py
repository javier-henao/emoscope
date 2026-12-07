"""Regla de urgencia operativa.

La regla es deliberadamente explícita y auditable: no es una caja negra. Un
comentario es urgente si el modelo detecta enojo con confianza suficiente o si
el sentimiento es negativo con confianza suficiente. El umbral se configura y
se prueba con una muestra etiquetada.
"""

from __future__ import annotations

from dataclasses import dataclass

from emoscope.config import Settings
from emoscope.domain import Emotion, Sentiment


@dataclass(frozen=True)
class UrgencyDecision:
    urgent: bool
    reason: str


def _validate_score(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} debe ser numérico")
    score = float(value)
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"{name} debe estar entre 0 y 1")
    return score


def decide_urgency(
    *,
    emotion: Emotion | str,
    emotion_score: float,
    sentiment: Sentiment | str,
    sentiment_score: float,
    settings: Settings,
) -> UrgencyDecision:
    """Decide si un comentario debe priorizarse para revisión humana."""
    try:
        emotion_value = Emotion(emotion)
        sentiment_value = Sentiment(sentiment)
    except ValueError as exc:
        raise ValueError("Emoción o sentimiento desconocido") from exc

    emotion_score = _validate_score(emotion_score, "emotion_score")
    sentiment_score = _validate_score(sentiment_score, "sentiment_score")

    anger_high = (
        emotion_value is Emotion.ANGER and emotion_score >= settings.urgent_emotion_threshold
    )
    negative_high = (
        sentiment_value is Sentiment.NEG and sentiment_score >= settings.urgent_sentiment_threshold
    )

    if anger_high and negative_high:
        return UrgencyDecision(
            True,
            "Enojo y sentimiento negativo con alta confianza; revisar primero.",
        )
    if anger_high:
        return UrgencyDecision(
            True,
            "Enojo detectado con alta confianza; revisar primero.",
        )
    if negative_high:
        return UrgencyDecision(
            True,
            "Sentimiento negativo con alta confianza; revisar primero.",
        )
    return UrgencyDecision(False, "Sin señal de urgencia por encima del umbral.")
