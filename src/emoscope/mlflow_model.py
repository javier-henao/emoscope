"""Modelo pyfunc para registrar la política de EmoScope en MLflow.

El artefacto encapsula el analizador demo y los umbrales de urgencia. No carga
pesos ni entrena: sirve para versionar y reproducir la política evaluada.
"""

from __future__ import annotations

from typing import Any

import mlflow.pyfunc
import pandas as pd

from emoscope.config import Settings
from emoscope.inference import DemoAnalyzer
from emoscope.urgent import decide_urgency


class EmoscopePyfunc(mlflow.pyfunc.PythonModel):
    """Política reproducible: texto -> sentimiento, emoción y urgencia."""

    def __init__(
        self,
        *,
        emotion_threshold: float = 0.70,
        sentiment_threshold: float = 0.70,
    ) -> None:
        self.emotion_threshold = emotion_threshold
        self.sentiment_threshold = sentiment_threshold
        self._analyzer = DemoAnalyzer()

    def predict(
        self,
        context: Any,
        model_input: pd.DataFrame,
        params: dict[str, Any] | None = None,
    ) -> pd.DataFrame:
        """Predice un DataFrame con columna ``text``."""
        if "text" not in model_input.columns:
            raise ValueError("El modelo espera una columna 'text'")
        settings = Settings(
            model_mode="demo",
            urgent_emotion_threshold=self.emotion_threshold,
            urgent_sentiment_threshold=self.sentiment_threshold,
        )
        rows: list[dict[str, object]] = []
        for text in model_input["text"].astype(str):
            prediction = self._analyzer.predict(text)
            decision = decide_urgency(
                emotion=prediction.emotion,
                emotion_score=prediction.emotion_score,
                sentiment=prediction.sentiment,
                sentiment_score=prediction.sentiment_score,
                settings=settings,
            )
            rows.append(
                {
                    "sentiment": prediction.sentiment.value,
                    "sentiment_score": prediction.sentiment_score,
                    "emotion": prediction.emotion.value,
                    "emotion_score": prediction.emotion_score,
                    "urgent": decision.urgent,
                    "urgency_reason": decision.reason,
                    "model_version": prediction.model_version,
                }
            )
        return pd.DataFrame(rows)
