"""NPS real de encuesta frente al proxy de recomendación emocional.

Una encuesta NPS trae dos cosas: la nota 0-10 («¿nos recomendarías?») y el
comentario libre. EmoScope ya entiende el comentario; aquí se guarda la nota y
se cruzan ambas lecturas. El valor está en las discrepancias: el cliente que
pone 9 pero escribe con enojo es un riesgo oculto que ninguna de las dos
métricas detecta por separado.

La nota se guarda en una tabla lateral (``nps_scores``) a través de
``AnalysisRepository``; no se modifica la tabla ``analyses``.
"""

from __future__ import annotations

import csv
import hashlib
import io
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from emoscope.csv_ingest import CsvRow, CsvValidationError, parse_csv
from emoscope.insights.proxy_evaluation import NPS_LABELS, cohen_kappa, paired_gap_interval
from emoscope.insights.relationship import NpsClass, classify_nps
from emoscope.repository import AnalysisRepository, StoredAnalysis

SCORE_COLUMN = "nps"
SURVEY_ID_PREFIX = "nps-"


def survey_analysis_id(raw_id: str) -> str:
    """Convierte el id de encuesta en un identificador opaco y sin colisiones.

    El id original puede ser un correo, una cédula o un ticket. Se guarda solo
    su hash; así no se persiste PII y no se sobrescribe un análisis normal.
    """
    digest = hashlib.sha256(raw_id.strip().encode("utf-8")).hexdigest()
    return f"{SURVEY_ID_PREFIX}{digest[:32]}"


def classify_score(score: int) -> NpsClass:
    """Escala estándar de NPS: 9-10 promotor, 7-8 pasivo, 0-6 detractor."""
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 10:
        raise ValueError("La nota NPS debe ser un entero entre 0 y 10")
    if score >= 9:
        return NpsClass.PROMOTER
    if score >= 7:
        return NpsClass.PASSIVE
    return NpsClass.DETRACTOR


# --------------------------------------------------------------------------- ingesta


@dataclass(frozen=True)
class SurveyRow:
    row: CsvRow
    score: int


def _parse_score(raw: str, row_id: str) -> int:
    value = raw.strip()
    if not value:
        raise CsvValidationError(f"La fila {row_id} no tiene nota NPS")
    try:
        number = float(value.replace(",", "."))
    except ValueError as exc:
        raise CsvValidationError(f"La nota NPS de la fila {row_id} no es un número") from exc
    if not number.is_integer() or not 0 <= number <= 10:
        raise CsvValidationError(f"La nota NPS de la fila {row_id} debe ser un entero de 0 a 10")
    return int(number)


def parse_survey_csv(
    data: bytes | str,
    *,
    max_rows: int,
    max_text_length: int,
) -> list[SurveyRow]:
    """Valida un CSV ``id,text,nps``.

    ``id`` y ``text`` pasan por el mismo validador del lote normal, así que se
    conservan sus reglas (UTF-8, duplicados, límites). Luego se lee ``nps``.
    """
    rows = parse_csv(data, max_rows=max_rows, max_text_length=max_text_length)
    text = data.decode("utf-8-sig") if isinstance(data, (bytes, bytearray)) else data
    reader = csv.DictReader(io.StringIO(text))
    headers = {(name or "").strip().lower(): name for name in reader.fieldnames or []}
    if SCORE_COLUMN not in headers or "id" not in headers:
        raise CsvValidationError("El CSV de encuesta debe tener las columnas id, text y nps")
    scores: dict[str, int] = {}
    for record in reader:
        row_id = (record.get(headers["id"]) or "").strip()
        if not row_id:
            continue
        scores[row_id] = _parse_score(record.get(headers[SCORE_COLUMN]) or "", row_id)
    missing = [row.id for row in rows if row.id not in scores]
    if missing:
        raise CsvValidationError(f"Faltan notas NPS en las filas: {', '.join(missing[:10])}")
    return [SurveyRow(row=row, score=scores[row.id]) for row in rows]


# --------------------------------------------------------------------------- persistencia


class NpsScoreStore:
    """Compatibilidad para pruebas; delega en el repositorio principal."""

    def __init__(self, repository: AnalysisRepository | str | Path):
        self._owns_repository = not isinstance(repository, AnalysisRepository)
        self.repository = AnalysisRepository(repository) if self._owns_repository else repository

    def save_many(self, scores: Mapping[str, int]) -> None:
        self.repository.save_nps_scores(scores)

    def all_scores(self) -> dict[str, int]:
        return self.repository.all_nps_scores()

    def keep_only(self, analysis_ids: Iterable[str]) -> int:
        return self.repository.prune_nps_scores(analysis_ids)

    def close(self) -> None:
        if self._owns_repository:
            self.repository.close()

    def __enter__(self) -> NpsScoreStore:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


# --------------------------------------------------------------------------- comparación


@dataclass(frozen=True)
class Discrepancy:
    analysis_id: str
    text: str
    score: int
    emotion_label: str
    kind: str

    @property
    def excerpt(self) -> str:
        return self.text if len(self.text) <= 140 else self.text[:137].rstrip() + "…"


@dataclass(frozen=True)
class SurveyComparison:
    total: int
    real_index: int
    emotional_index: int
    agreement: float
    matrix: dict[str, dict[str, int]]
    hidden_risks: list[Discrepancy]
    silent_fans: list[Discrepancy]
    hidden_risk_total: int
    silent_fan_total: int
    kappa: float | None = None
    gap_low: float | None = None
    gap_high: float | None = None

    @property
    def has_data(self) -> bool:
        return self.total > 0

    @property
    def gap(self) -> int:
        return self.real_index - self.emotional_index


def _index(counts: Counter[NpsClass], total: int) -> int:
    if not total:
        return 0
    return round((counts[NpsClass.PROMOTER] - counts[NpsClass.DETRACTOR]) * 100 / total)


def compare_survey(
    history: Iterable[StoredAnalysis],
    scores: Mapping[str, int],
    *,
    examples: int = 5,
) -> SurveyComparison:
    """Cruza la nota declarada con la emoción escrita en el mismo comentario."""
    pairs = [
        (stored, classify_score(scores[stored.analysis.id]), classify_nps(stored.analysis))
        for stored in history
        if stored.analysis.id in scores
    ]
    total = len(pairs)
    real_counts = Counter(real for _, real, _ in pairs)
    emotional_counts = Counter(emo for _, _, emo in pairs)
    matrix = {real.value: {emo.value: 0 for emo in NpsClass} for real in NpsClass}
    hidden: list[Discrepancy] = []
    fans: list[Discrepancy] = []
    for stored, real, emo in pairs:
        matrix[real.value][emo.value] += 1
        analysis = stored.analysis
        score = scores[analysis.id]
        if real is not NpsClass.DETRACTOR and emo is NpsClass.DETRACTOR:
            hidden.append(
                Discrepancy(
                    analysis.id, analysis.text, score, analysis.emotion_label, "hidden_risk"
                )
            )
        elif real is NpsClass.DETRACTOR and emo is NpsClass.PROMOTER:
            fans.append(
                Discrepancy(analysis.id, analysis.text, score, analysis.emotion_label, "silent_fan")
            )
    hidden.sort(key=lambda d: -d.score)
    fans.sort(key=lambda d: d.score)
    agree = sum(matrix[c.value][c.value] for c in NpsClass)
    real_labels = [real.value for _, real, _ in pairs]
    proxy_labels = [emo.value for _, _, emo in pairs]
    kappa = cohen_kappa(real_labels, proxy_labels, NPS_LABELS) if total else None
    gap_low = gap_high = None
    if total >= 2:
        _, gap_low, gap_high = paired_gap_interval(real_labels, proxy_labels)
    return SurveyComparison(
        total=total,
        real_index=_index(real_counts, total),
        emotional_index=_index(emotional_counts, total),
        agreement=round(agree * 100 / total, 1) if total else 0.0,
        matrix=matrix,
        hidden_risks=hidden[:examples],
        silent_fans=fans[:examples],
        hidden_risk_total=len(hidden),
        silent_fan_total=len(fans),
        kappa=kappa,
        gap_low=gap_low,
        gap_high=gap_high,
    )
