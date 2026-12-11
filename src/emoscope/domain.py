"""Tipos del dominio de EmoScope.

El dominio no depende de FastAPI, Transformers ni de la base de datos. Las
pruebas pueden ejercitarlo sin descargar modelos.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Emotion(StrEnum):
    """Emociones de Ekman más la clase ``others`` del modelo."""

    ANGER = "anger"
    DISGUST = "disgust"
    FEAR = "fear"
    JOY = "joy"
    SADNESS = "sadness"
    SURPRISE = "surprise"
    OTHERS = "others"

    @property
    def label_es(self) -> str:
        return {
            "anger": "Enojo",
            "disgust": "Asco",
            "fear": "Miedo",
            "joy": "Alegría",
            "sadness": "Tristeza",
            "surprise": "Sorpresa",
            "others": "Otra / neutral",
        }[self.value]


class Sentiment(StrEnum):
    """Polaridad del sentimiento."""

    POS = "POS"
    NEU = "NEU"
    NEG = "NEG"

    @property
    def label_es(self) -> str:
        return {"POS": "Positivo", "NEU": "Neutro", "NEG": "Negativo"}[self.value]


class Urgency(StrEnum):
    """Prioridad operativa para el agente de servicio al cliente."""

    URGENT = "urgent"
    NORMAL = "normal"


@dataclass(frozen=True)
class Analysis:
    """Resultado completo de un comentario analizado."""

    id: str
    text: str
    sentiment: Sentiment
    sentiment_score: float
    emotion: Emotion
    emotion_score: float
    urgent: bool
    urgency_reason: str = ""
    model_version: str = ""
    reviewed: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("El id es obligatorio")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("El texto es obligatorio")
        if not isinstance(self.urgent, bool):
            raise ValueError("urgent debe ser booleano")
        if not isinstance(self.reviewed, bool):
            raise ValueError("reviewed debe ser booleano")
        if not isinstance(self.urgency_reason, str):
            raise ValueError("urgency_reason debe ser texto")
        if not isinstance(self.model_version, str):
            raise ValueError("model_version debe ser texto")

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

    @property
    def sentiment_label(self) -> str:
        return self.sentiment.label_es

    @property
    def emotion_label(self) -> str:
        return self.emotion.label_es

    @property
    def urgency(self) -> Urgency:
        return Urgency.URGENT if self.urgent else Urgency.NORMAL

    @property
    def sentiment_percent(self) -> float:
        return round(self.sentiment_score * 100, 1)

    @property
    def emotion_percent(self) -> float:
        return round(self.emotion_score * 100, 1)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "text": self.text,
            "sentiment": self.sentiment.value,
            "sentiment_label": self.sentiment_label,
            "sentiment_score": round(self.sentiment_score, 6),
            "emotion": self.emotion.value,
            "emotion_label": self.emotion_label,
            "emotion_score": round(self.emotion_score, 6),
            "urgent": self.urgent,
            "urgency": self.urgency.value,
            "urgency_reason": self.urgency_reason,
            "model_version": self.model_version,
        }
