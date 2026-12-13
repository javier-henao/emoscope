"""Alerta de pico de detractores.

Regla explícita y estadística, en la misma línea de la regla de urgencia: el
último día con comentarios dispara una alerta si

1. tiene al menos ``min_detractors`` detractores, y
2. el límite inferior del intervalo de Wilson al 95% de su proporción de
   detractores supera la proporción agregada de los días anteriores.

Usar el límite inferior (y no la proporción puntual) evita falsas alarmas en
días con pocos comentarios: con 3 de 4 detractores el intervalo es muy ancho.

La alerta propone escalar el caso más grave del día con el flujo de correo que
ya existe (informe interno), sin enviar nada de forma automática.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from emoscope.insights.relationship import NpsClass, classify_nps
from emoscope.repository import StoredAnalysis

MIN_DETRACTORS = 3
BASELINE_DAYS = 14
Z_95 = 1.96

_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


@dataclass(frozen=True)
class SpikeAlert:
    day: date
    detractors: int
    total: int
    share: float
    baseline_share: float
    wilson_low: float
    escalate_id: str
    escalate_text: str
    is_today: bool

    @property
    def jump(self) -> float:
        return round(self.share - self.baseline_share, 1)

    @property
    def day_label(self) -> str:
        return f"{self.day.day} {_MONTHS[self.day.month - 1]}"


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    """Intervalo de Wilson para una proporción, en porcentaje."""
    if isinstance(successes, bool) or isinstance(total, bool):
        raise ValueError("Los conteos deben ser enteros")
    if total <= 0:
        return 0.0, 0.0
    if not 0 <= successes <= total:
        raise ValueError("successes debe estar entre 0 y total")
    p = successes / total
    denominator = 1 + z**2 / total
    center = (p + z**2 / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denominator
    return max(0.0, (center - half) * 100), min(100.0, (center + half) * 100)


def _local_day(value: str) -> date | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed.date()
    return parsed.astimezone().date()


def _severity(stored: StoredAnalysis) -> tuple[int, float]:
    analysis = stored.analysis
    return (int(analysis.urgent), analysis.sentiment_score + analysis.emotion_score)


def detect_spike(
    history: Iterable[StoredAnalysis],
    *,
    min_detractors: int = MIN_DETRACTORS,
    baseline_days: int = BASELINE_DAYS,
    today: date | None = None,
) -> SpikeAlert | None:
    """Devuelve la alerta del último día con datos, o ``None`` si no hay pico."""
    days: dict[date, list[tuple[StoredAnalysis, bool]]] = {}
    for stored in history:
        day = _local_day(stored.created_at)
        if day is None:
            continue
        is_detractor = classify_nps(stored.analysis) is NpsClass.DETRACTOR
        days.setdefault(day, []).append((stored, is_detractor))
    if len(days) < 2:
        return None

    ordered = sorted(days)
    latest_day = ordered[-1]
    baseline = ordered[-(baseline_days + 1) : -1]
    baseline_total = sum(len(days[day]) for day in baseline)
    baseline_detractors = sum(flag for day in baseline for _, flag in days[day])
    baseline_share = baseline_detractors * 100 / baseline_total

    latest = days[latest_day]
    detractors = [stored for stored, flag in latest if flag]
    share = len(detractors) * 100 / len(latest)
    wilson_low, _ = wilson_interval(len(detractors), len(latest))
    if len(detractors) < min_detractors or wilson_low <= baseline_share:
        return None

    worst = max(detractors, key=_severity)
    today = today or datetime.now().astimezone().date()
    return SpikeAlert(
        day=latest_day,
        detractors=len(detractors),
        total=len(latest),
        share=round(share, 1),
        baseline_share=round(baseline_share, 1),
        wilson_low=round(wilson_low, 1),
        escalate_id=worst.analysis.id,
        escalate_text=worst.analysis.text,
        is_today=latest_day == today,
    )
