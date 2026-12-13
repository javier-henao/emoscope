"""Validación externa del proxy de recomendación con una encuesta NPS.

La evaluación de ``proxy_evaluation`` mide fidelidad (proxy frente a
etiquetas humanas). Aquí se mide **validez externa**: la postura que el proxy
lee en el comentario frente a la nota 0-10 que dio el mismo cliente.

Se reporta la brecha de índices con su intervalo de confianza, la kappa de
Cohen y la matriz de confusión, junto con los metadatos de la ola (nombre,
fechas de recolección y si la fuente es real o sintética). El resultado solo
contiene agregados: nunca textos ni identificadores de la encuesta.

El proxy **no** es un NPS oficial; esta validación dice cuánto se parece.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from emoscope.domain import Analysis
from emoscope.inference import TextAnalyzer
from emoscope.insights.nps_survey import SurveyRow, classify_score
from emoscope.insights.proxy_evaluation import NPS_LABELS, cohen_kappa, paired_gap_interval
from emoscope.insights.relationship import PROMOTER_MIN_SCORE, classify_nps

SOURCE_KINDS = ("real", "sintetica")
SMALL_SAMPLE = 30


@dataclass(frozen=True)
class SurveyWave:
    """Metadatos de una ola de encuesta: qué se midió, cuándo y de qué fuente."""

    name: str
    collected_from: date
    collected_to: date
    source_kind: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("La ola necesita un nombre")
        if self.collected_from > self.collected_to:
            raise ValueError("La fecha inicial de recolección es posterior a la final")
        if self.source_kind not in SOURCE_KINDS:
            raise ValueError(f"source_kind debe ser uno de {', '.join(SOURCE_KINDS)}")


@dataclass(frozen=True)
class SurveyValidation:
    wave: SurveyWave
    model_version: str
    promoter_min: float
    source_sha256: str
    n: int
    real_index: int
    proxy_index: int
    gap: float
    gap_low: float
    gap_high: float
    kappa: float
    accuracy: float
    confusion: dict[str, dict[str, int]]
    real_distribution: dict[str, int]

    @property
    def small_sample(self) -> bool:
        return self.n < SMALL_SAMPLE

    def to_dict(self) -> dict[str, object]:
        return {
            "label": "proxy de recomendación (no es NPS oficial)",
            "wave": {
                "name": self.wave.name,
                "collected_from": self.wave.collected_from.isoformat(),
                "collected_to": self.wave.collected_to.isoformat(),
                "source_kind": self.wave.source_kind,
            },
            "source_sha256": self.source_sha256,
            "model_version": self.model_version,
            "promoter_min": self.promoter_min,
            "n": self.n,
            "real_index": self.real_index,
            "proxy_index": self.proxy_index,
            "gap": round(self.gap, 1),
            "gap_ci95": [round(self.gap_low, 1), round(self.gap_high, 1)],
            "kappa": round(self.kappa, 4),
            "accuracy": round(self.accuracy, 4),
            "confusion": self.confusion,
            "real_distribution": self.real_distribution,
            "small_sample": self.small_sample,
        }


def _index(labels: Sequence[str]) -> int:
    counts = Counter(labels)
    return round((counts["promoter"] - counts["detractor"]) * 100 / len(labels))


def validate_survey(
    rows: Sequence[SurveyRow],
    analyzer: TextAnalyzer,
    wave: SurveyWave,
    *,
    source_sha256: str,
    promoter_min: float = PROMOTER_MIN_SCORE,
) -> SurveyValidation:
    """Compara la postura por nota (fila) con la postura del proxy (columna)."""
    if len(rows) < 2:
        raise ValueError("Se necesitan al menos 2 respuestas para validar el proxy")
    real: list[str] = []
    proxy: list[str] = []
    model_version = ""
    for survey_row in rows:
        raw = analyzer.predict(survey_row.row.text)
        model_version = raw.model_version
        analysis = Analysis(
            id=survey_row.row.id,
            text=survey_row.row.text,
            sentiment=raw.sentiment,
            sentiment_score=raw.sentiment_score,
            emotion=raw.emotion,
            emotion_score=raw.emotion_score,
            urgent=False,
        )
        real.append(classify_score(survey_row.score).value)
        proxy.append(classify_nps(analysis, promoter_min=promoter_min).value)
    confusion = {r: dict.fromkeys(NPS_LABELS, 0) for r in NPS_LABELS}
    for r, p in zip(real, proxy, strict=True):
        confusion[r][p] += 1
    gap, gap_low, gap_high = paired_gap_interval(real, proxy)
    return SurveyValidation(
        wave=wave,
        model_version=model_version,
        promoter_min=promoter_min,
        source_sha256=source_sha256,
        n=len(rows),
        real_index=_index(real),
        proxy_index=_index(proxy),
        gap=gap,
        gap_low=gap_low,
        gap_high=gap_high,
        kappa=cohen_kappa(real, proxy, NPS_LABELS),
        accuracy=sum(r == p for r, p in zip(real, proxy, strict=True)) / len(real),
        confusion=confusion,
        real_distribution={label: real.count(label) for label in NPS_LABELS},
    )
