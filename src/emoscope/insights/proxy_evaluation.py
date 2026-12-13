"""Evaluación del proxy de recomendación como estimador.

Pregunta que responde: si aplico la regla del proxy a lo que predice el
modelo, ¿obtengo la misma postura que si la aplicara a las etiquetas humanas?
Mide cuánto del error del modelo se propaga al Radar.

Lo que **no** responde: si el proxy coincide con la nota 0-10 que daría
el cliente. Para eso se necesita una encuesta real con nota y comentario; el
Radar ya la recibe (``/relacionamiento/encuesta``) y la compara con
``compare_survey``. Mientras no exista, la validez externa es una hipótesis.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.evaluation import EvalRow, macro_f1
from emoscope.inference import TextAnalyzer
from emoscope.insights.relationship import (
    NEGATIVE_EMOTION_MIN_SCORE,
    PROMOTER_MIN_SCORE,
    NpsClass,
    classify_nps,
)

NPS_LABELS = tuple(c.value for c in NpsClass)
SWEEP_THRESHOLDS = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90)


def cohen_kappa(true: Sequence[str], pred: Sequence[str], labels: Sequence[str]) -> float:
    """Kappa de Cohen: acuerdo observado corregido por el acuerdo esperado al azar."""
    if len(true) != len(pred):
        raise ValueError("true y pred deben tener el mismo largo")
    n = len(true)
    if n == 0:
        raise ValueError("No hay observaciones para calcular kappa")
    observed = sum(t == p for t, p in zip(true, pred, strict=True)) / n
    true_counts, pred_counts = Counter(true), Counter(pred)
    expected = sum(true_counts[label] * pred_counts[label] for label in labels) / (n * n)
    if expected == 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1 - expected)


_POSTURE_POINTS = {"promoter": 100, "passive": 0, "detractor": -100}


def paired_gap_interval(
    real: Sequence[str], proxy: Sequence[str], *, z: float = 1.96
) -> tuple[float, float, float]:
    """Brecha real - proxy en puntos de índice, con IC normal de diferencias pareadas.

    Cada respuesta aporta ``d = puntos(real) - puntos(proxy)`` (promotor 100,
    pasivo 0, detractor -100). La media de ``d`` es exactamente la diferencia de
    índices; su error estándar es ``sd(d)/√n`` porque la nota y el proxy salen
    del mismo cliente (muestras pareadas, no independientes).
    """
    if len(real) != len(proxy):
        raise ValueError("real y proxy deben tener el mismo largo")
    n = len(real)
    if n < 2:
        raise ValueError("Se necesitan al menos 2 respuestas para el intervalo")
    diffs = [_POSTURE_POINTS[r] - _POSTURE_POINTS[p] for r, p in zip(real, proxy, strict=True)]
    mean = sum(diffs) / n
    variance = sum((d - mean) ** 2 for d in diffs) / (n - 1)
    half = z * math.sqrt(variance / n)
    return mean, mean - half, mean + half


def _nps_index(classes: Iterable[str]) -> int:
    counts = Counter(classes)
    total = sum(counts.values())
    if not total:
        return 0
    return round((counts["promoter"] - counts["detractor"]) * 100 / total)


def gold_class(row: EvalRow) -> NpsClass:
    """Postura según las etiquetas humanas (confianza 1, porque son la referencia)."""
    return classify_nps(
        Analysis(
            id=row.id,
            text=row.text,
            sentiment=Sentiment(row.sentiment),
            sentiment_score=1.0,
            emotion=Emotion(row.emotion),
            emotion_score=1.0,
            urgent=row.urgent,
        )
    )


@dataclass(frozen=True)
class ProxyPoint:
    """Resultado del proxy con un umbral de promotor dado."""

    promoter_min: float
    accuracy: float
    kappa: float
    macro_f1: float
    gold_index: int
    predicted_index: int

    @property
    def index_bias(self) -> int:
        return self.predicted_index - self.gold_index


@dataclass(frozen=True)
class ProxyEvaluation:
    model_version: str
    n: int
    selected: ProxyPoint
    sweep: tuple[ProxyPoint, ...]
    confusion: dict[str, dict[str, int]]
    gold_distribution: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        def point(p: ProxyPoint) -> dict[str, object]:
            return {
                "promoter_min": p.promoter_min,
                "accuracy": round(p.accuracy, 4),
                "kappa": round(p.kappa, 4),
                "macro_f1": round(p.macro_f1, 4),
                "gold_index": p.gold_index,
                "predicted_index": p.predicted_index,
                "index_bias": p.index_bias,
            }

        return {
            "model_version": self.model_version,
            "n": self.n,
            "selected": point(self.selected),
            "sweep": [point(p) for p in self.sweep],
            "confusion": self.confusion,
            "gold_distribution": self.gold_distribution,
            "negative_emotion_min": NEGATIVE_EMOTION_MIN_SCORE,
        }


def _point(
    gold: Sequence[str],
    predictions: Sequence[Analysis],
    promoter_min: float,
) -> tuple[ProxyPoint, list[str]]:
    pred = [classify_nps(a, promoter_min=promoter_min).value for a in predictions]
    accuracy = sum(g == p for g, p in zip(gold, pred, strict=True)) / len(gold)
    return (
        ProxyPoint(
            promoter_min=promoter_min,
            accuracy=accuracy,
            kappa=cohen_kappa(gold, pred, NPS_LABELS),
            macro_f1=macro_f1(list(gold), pred, NPS_LABELS),
            gold_index=_nps_index(gold),
            predicted_index=_nps_index(pred),
        ),
        pred,
    )


def evaluate_proxy(
    rows: Sequence[EvalRow],
    analyzer: TextAnalyzer,
    *,
    promoter_min: float = PROMOTER_MIN_SCORE,
    thresholds: Sequence[float] = SWEEP_THRESHOLDS,
) -> ProxyEvaluation:
    """Compara la postura de las etiquetas humanas con la de las predicciones."""
    if not rows:
        raise ValueError("No hay filas para evaluar")
    gold = [gold_class(row).value for row in rows]
    predictions: list[Analysis] = []
    model_version = ""
    for row in rows:
        raw = analyzer.predict(row.text)
        model_version = raw.model_version
        predictions.append(
            Analysis(
                id=row.id,
                text=row.text,
                sentiment=raw.sentiment,
                sentiment_score=raw.sentiment_score,
                emotion=raw.emotion,
                emotion_score=raw.emotion_score,
                urgent=False,
            )
        )
    selected, selected_pred = _point(gold, predictions, promoter_min)
    sweep = tuple(_point(gold, predictions, t)[0] for t in thresholds)
    confusion = {g: dict.fromkeys(NPS_LABELS, 0) for g in NPS_LABELS}
    for g, p in zip(gold, selected_pred, strict=True):
        confusion[g][p] += 1
    return ProxyEvaluation(
        model_version=model_version,
        n=len(rows),
        selected=selected,
        sweep=sweep,
        confusion=confusion,
        gold_distribution=dict(Counter(gold)),
    )
