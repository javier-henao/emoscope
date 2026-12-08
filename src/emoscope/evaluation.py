"""Evaluación reproducible por métricas, subgrupos y latencia.

No depende de MLflow ni de sklearn: la lógica de medición es parte del paquete y
puede probarse en CI. El script de experimentos se encarga de registrar los
resultados en MLflow.
"""

from __future__ import annotations

import csv
import math
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from emoscope.config import Settings
from emoscope.inference import TextAnalyzer
from emoscope.privacy import redact_pii
from emoscope.urgent import decide_urgency

SENTIMENT_LABELS = ("POS", "NEU", "NEG")
EMOTION_LABELS = ("anger", "disgust", "fear", "joy", "sadness", "surprise", "others")


@dataclass(frozen=True)
class EvalRow:
    """Una fila etiquetada de la muestra de evaluación."""

    id: str
    text: str
    sentiment: str
    emotion: str
    urgent: bool
    channel: str
    customer_type: str

    def __post_init__(self) -> None:
        if self.sentiment not in SENTIMENT_LABELS:
            raise ValueError(f"Sentimiento inválido en {self.id}: {self.sentiment}")
        if self.emotion not in EMOTION_LABELS:
            raise ValueError(f"Emoción inválida en {self.id}: {self.emotion}")


@dataclass(frozen=True)
class PredictionRow:
    """Predicción y metadatos de una fila evaluada."""

    id: str
    text: str
    true_sentiment: str
    pred_sentiment: str
    true_emotion: str
    pred_emotion: str
    true_urgent: bool
    pred_urgent: bool
    sentiment_score: float
    emotion_score: float
    latency_ms: float
    channel: str
    customer_type: str


@dataclass(frozen=True)
class EvaluationResult:
    """Resultado agregado de una evaluación."""

    metrics: dict[str, float]
    predictions: tuple[PredictionRow, ...]
    subgroup_metrics: tuple[dict[str, object], ...]
    sentiment_confusion: dict[str, dict[str, int]]
    emotion_confusion: dict[str, dict[str, int]]


def load_eval_rows(path: str | Path) -> list[EvalRow]:
    """Carga un CSV etiquetado con columnas id,text,sentiment,emotion,urgent,channel,customer_type."""
    rows: list[EvalRow] = []
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"id", "text", "sentiment", "emotion", "urgent", "channel", "customer_type"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Faltan columnas de evaluación: {sorted(missing)}")
        for raw in reader:
            urgent = raw["urgent"].strip().lower() in {"1", "true", "sí", "si"}
            rows.append(
                EvalRow(
                    id=raw["id"].strip(),
                    text=raw["text"].strip(),
                    sentiment=raw["sentiment"].strip().upper(),
                    emotion=raw["emotion"].strip().lower(),
                    urgent=urgent,
                    channel=raw["channel"].strip(),
                    customer_type=raw["customer_type"].strip(),
                )
            )
    if not rows:
        raise ValueError("El CSV de evaluación está vacío")
    return rows


def _safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def _prf(true: list[str], pred: list[str], label: str) -> tuple[float, float, float]:
    tp = sum(1 for t, p in zip(true, pred, strict=True) if t == label and p == label)
    fp = sum(1 for t, p in zip(true, pred, strict=True) if t != label and p == label)
    fn = sum(1 for t, p in zip(true, pred, strict=True) if t == label and p != label)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    return precision, recall, f1


def macro_f1(true: list[str], pred: list[str], labels: tuple[str, ...]) -> float:
    """Macro F1 sin dependencias externas."""
    scores = [_prf(true, pred, label)[2] for label in labels]
    return _safe_div(sum(scores), len(scores))


def _confusion(
    true: list[str], pred: list[str], labels: tuple[str, ...]
) -> dict[str, dict[str, int]]:
    matrix = {label: dict.fromkeys(labels, 0) for label in labels}
    for expected, actual in zip(true, pred, strict=True):
        if expected in matrix and actual in matrix[expected]:
            matrix[expected][actual] += 1
    return matrix


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return ordered[index]


def _urgent_metrics(predictions: tuple[PredictionRow, ...]) -> tuple[float, float, float]:
    true = [row.true_urgent for row in predictions]
    pred = [row.pred_urgent for row in predictions]
    tp = sum(1 for t, p in zip(true, pred, strict=True) if t and p)
    fp = sum(1 for t, p in zip(true, pred, strict=True) if not t and p)
    fn = sum(1 for t, p in zip(true, pred, strict=True) if t and not p)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    return recall, precision, f1


def _subgroup_rows(predictions: tuple[PredictionRow, ...], field: str) -> list[dict[str, object]]:
    groups: dict[str, list[PredictionRow]] = defaultdict(list)
    for row in predictions:
        groups[str(getattr(row, field))].append(row)
    output: list[dict[str, object]] = []
    for group, rows in sorted(groups.items()):
        subset = tuple(rows)
        recall, precision, f1 = _urgent_metrics(subset)
        output.append(
            {
                "dimension": field,
                "group": group,
                "samples": len(rows),
                "urgent_recall": round(recall, 4),
                "urgent_precision": round(precision, 4),
                "urgent_f1": round(f1, 4),
                "sentiment_macro_f1": round(
                    macro_f1(
                        [row.true_sentiment for row in subset],
                        [row.pred_sentiment for row in subset],
                        SENTIMENT_LABELS,
                    ),
                    4,
                ),
            }
        )
    return output


def evaluate(
    analyzer: TextAnalyzer,
    rows: list[EvalRow],
    settings: Settings,
) -> EvaluationResult:
    """Ejecuta una evaluación completa y devuelve métricas + predicciones."""
    predictions: list[PredictionRow] = []
    for row in rows:
        started = time.perf_counter()
        raw = analyzer.predict(row.text)
        elapsed_ms = (time.perf_counter() - started) * 1000
        decision = decide_urgency(
            emotion=raw.emotion,
            emotion_score=raw.emotion_score,
            sentiment=raw.sentiment,
            sentiment_score=raw.sentiment_score,
            settings=settings,
        )
        predictions.append(
            PredictionRow(
                id=row.id,
                text=redact_pii(row.text) if settings.redact_pii else row.text,
                true_sentiment=row.sentiment,
                pred_sentiment=raw.sentiment.value,
                true_emotion=row.emotion,
                pred_emotion=raw.emotion.value,
                true_urgent=row.urgent,
                pred_urgent=decision.urgent,
                sentiment_score=raw.sentiment_score,
                emotion_score=raw.emotion_score,
                latency_ms=round(elapsed_ms, 3),
                channel=row.channel,
                customer_type=row.customer_type,
            )
        )
    frozen = tuple(predictions)
    true_sentiment = [row.true_sentiment for row in frozen]
    pred_sentiment = [row.pred_sentiment for row in frozen]
    true_emotion = [row.true_emotion for row in frozen]
    pred_emotion = [row.pred_emotion for row in frozen]
    recall, precision, urgent_f1 = _urgent_metrics(frozen)
    metrics = {
        "samples": float(len(frozen)),
        "sentiment_macro_f1": round(macro_f1(true_sentiment, pred_sentiment, SENTIMENT_LABELS), 4),
        "sentiment_accuracy": round(
            _safe_div(
                sum(1 for t, p in zip(true_sentiment, pred_sentiment, strict=True) if t == p),
                len(frozen),
            ),
            4,
        ),
        "emotion_macro_f1": round(macro_f1(true_emotion, pred_emotion, EMOTION_LABELS), 4),
        "urgent_recall": round(recall, 4),
        "urgent_precision": round(precision, 4),
        "urgent_f1": round(urgent_f1, 4),
        "latency_p50_ms": round(_percentile([row.latency_ms for row in frozen], 50), 3),
        "latency_p95_ms": round(_percentile([row.latency_ms for row in frozen], 95), 3),
    }
    subgroups = (
        *_subgroup_rows(frozen, "channel"),
        *_subgroup_rows(frozen, "customer_type"),
    )
    return EvaluationResult(
        metrics=metrics,
        predictions=frozen,
        subgroup_metrics=subgroups,
        sentiment_confusion=_confusion(true_sentiment, pred_sentiment, SENTIMENT_LABELS),
        emotion_confusion=_confusion(true_emotion, pred_emotion, EMOTION_LABELS),
    )


def select_candidate(
    results: list[tuple[str, EvaluationResult]], *, minimum_recall: float = 0.85
) -> tuple[str, EvaluationResult, bool]:
    """Elige el mejor F1 urgente; el booleano indica si cumple el recall mínimo.

    Si ningún run cumple el umbral, devuelve el mejor disponible con ``False``
    para que el llamador documente la brecha y no lo promueva a producción.
    """
    eligible = [
        (name, result)
        for name, result in results
        if result.metrics["urgent_recall"] >= minimum_recall
    ]
    pool = eligible or results
    name, selected = max(
        pool, key=lambda item: (item[1].metrics["urgent_f1"], item[1].metrics["urgent_recall"])
    )
    return name, selected, bool(eligible)
