"""Radar de Relación: proxy de recomendación, segmentos, ciclo cerrado y valor en riesgo.

El NPS clásico pregunta «¿nos recomendarías?» en una escala 0-10. EmoScope no
tiene esa nota, pero sí tiene lo que el cliente escribió. Este módulo estima la
postura de cada comentario (promotor, pasivo o detractor) a partir del
sentimiento y la emoción ya calculados, con reglas explícitas y auditables. Es
un **proxy de recomendación**, no reemplaza una encuesta, y así se rotula en la UI.

Todo es puro y determinista: recibe análisis guardados y devuelve números.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from statistics import median

from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.repository import EmailDelivery, StoredAnalysis

PROMOTER_MIN_SCORE = 0.60
"""Confianza mínima de sentimiento positivo para contar como promotor."""

NEGATIVE_EMOTION_MIN_SCORE = 0.50
"""Confianza mínima de enojo o asco para contar como detractor aunque el texto sea neutro."""

NEGATIVE_EMOTIONS = frozenset({Emotion.ANGER, Emotion.DISGUST})
WARM_EMOTIONS = frozenset({Emotion.JOY, Emotion.SURPRISE})
CUSTOMER_EMAIL_KINDS = frozenset({"reply", "customer_reply"})
TREND_DAYS = 14
DRIVER_LIMIT = 6
MIN_DRIVER_SAMPLE = 10
"""Comentarios mínimos en un grupo (detractores o promotores) para buscar patrones."""

DRIVER_ALPHA = 0.05
"""Nivel de significancia de la prueba exacta de Fisher para las palabras causa."""

SMALL_SAMPLE = 30
"""Por debajo de esta base el índice se rotula como muestra pequeña."""

Z_95 = 1.96


class NpsClass(StrEnum):
    PROMOTER = "promoter"
    PASSIVE = "passive"
    DETRACTOR = "detractor"

    @property
    def label_es(self) -> str:
        return {
            "promoter": "Promotores",
            "passive": "Pasivos",
            "detractor": "Detractores",
        }[self.value]


def classify_nps(
    analysis: Analysis,
    *,
    promoter_min: float = PROMOTER_MIN_SCORE,
    negative_emotion_min: float = NEGATIVE_EMOTION_MIN_SCORE,
) -> NpsClass:
    """Ubica un comentario en la escala promotor / pasivo / detractor.

    Los umbrales son parámetros para poder evaluarlos (barrido de sensibilidad
    en ``scripts/evaluate_nps_proxy.py``); la UI usa los valores por defecto.
    """
    if analysis.sentiment is Sentiment.NEG:
        return NpsClass.DETRACTOR
    if analysis.emotion in NEGATIVE_EMOTIONS and analysis.emotion_score >= negative_emotion_min:
        return NpsClass.DETRACTOR
    if analysis.sentiment is Sentiment.POS and analysis.sentiment_score >= promoter_min:
        return NpsClass.PROMOTER
    return NpsClass.PASSIVE


# --------------------------------------------------------------------------- segmentos


@dataclass(frozen=True)
class Play:
    """Jugada de relacionamiento recomendada para un segmento."""

    action: str
    owner: str
    sla: str


@dataclass(frozen=True)
class Segment:
    key: str
    name: str
    tagline: str
    count: int
    percent: float
    play: Play
    href: str


SEGMENT_DEFINITIONS: tuple[tuple[str, str, str, Play, str], ...] = (
    (
        "critical",
        "Críticos",
        "Detractores con señal de urgencia: riesgo de fuga y de ruido público.",
        Play(
            action="Llamada personal, reconocer el error y ofrecer una compensación concreta.",
            owner="Líder de servicio",
            sla="Antes de 24 h",
        ),
        "/historial?filtro=urgentes&orden=prioridad",
    ),
    (
        "at_risk",
        "En riesgo",
        "Molestos pero sin urgencia: si nadie responde, se convierten en críticos.",
        Play(
            action="Respuesta empática por correo y seguimiento a los 7 días.",
            owner="Agente de servicio",
            sla="Antes de 72 h",
        ),
        "/historial?filtro=pendientes&orden=prioridad",
    ),
    (
        "silent",
        "Satisfechos silenciosos",
        "Ni fans ni quejosos: la base que la competencia puede llevarse.",
        Play(
            action="Pedir una sugerencia de mejora y ofrecer un beneficio de permanencia.",
            owner="Marketing relacional",
            sla="Campaña mensual",
        ),
        "/historial",
    ),
    (
        "ambassadors",
        "Embajadores",
        "Clientes que ya hablan bien de la marca: el activo comercial más barato.",
        Play(
            action="Invitar a reseña pública, programa de referidos o caso de éxito.",
            owner="Comercial / Marketing",
            sla="Antes de 7 días",
        ),
        "/historial",
    ),
)


def _segment_key(analysis: Analysis, nps: NpsClass) -> str:
    if nps is NpsClass.DETRACTOR:
        return "critical" if analysis.urgent else "at_risk"
    if nps is NpsClass.PROMOTER:
        return "ambassadors"
    return "silent"


# --------------------------------------------------------------------------- ciclo cerrado


@dataclass(frozen=True)
class ClosedLoop:
    """Cuánto del dolor detectado ya tuvo una respuesta humana."""

    detractors: int
    reviewed: int
    contacted: int
    attended: int
    open: int
    median_hours_to_contact: float | None

    @property
    def rate(self) -> float:
        return _percent(self.attended, self.detractors)


def _parse_iso(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def _closed_loop(
    detractors: Sequence[StoredAnalysis],
    deliveries: Mapping[str, Sequence[EmailDelivery]],
) -> ClosedLoop:
    reviewed = contacted = attended = 0
    hours: list[float] = []
    for stored in detractors:
        sent = [
            delivery
            for delivery in deliveries.get(stored.analysis.id, ())
            if delivery.status == "sent" and delivery.kind in CUSTOMER_EMAIL_KINDS
        ]
        is_reviewed = stored.analysis.reviewed
        reviewed += is_reviewed
        contacted += bool(sent)
        attended += is_reviewed or bool(sent)
        created = _parse_iso(stored.created_at)
        sent_times = [t for t in (_parse_iso(d.created_at) for d in sent) if t is not None]
        if created is not None and sent_times:
            delta = (min(sent_times) - created).total_seconds() / 3600
            hours.append(max(delta, 0.0))
    total = len(detractors)
    return ClosedLoop(
        detractors=total,
        reviewed=reviewed,
        contacted=contacted,
        attended=attended,
        open=total - attended,
        median_hours_to_contact=round(median(hours), 1) if hours else None,
    )


# --------------------------------------------------------------------------- drivers

STOPWORDS = frozenset(
    [
        "a",
        "al",
        "algo",
        "algun",
        "alguna",
        "algunas",
        "alguno",
        "algunos",
        "ante",
        "antes",
        "aqui",
        "asi",
        "aun",
        "aunque",
        "cada",
        "como",
        "con",
        "contra",
        "cual",
        "cuando",
        "de",
        "del",
        "desde",
        "donde",
        "dos",
        "el",
        "ella",
        "ellas",
        "ello",
        "ellos",
        "en",
        "entre",
        "era",
        "eran",
        "es",
        "esa",
        "esas",
        "ese",
        "eso",
        "esos",
        "esta",
        "estaba",
        "estado",
        "estan",
        "estar",
        "este",
        "esto",
        "estos",
        "estoy",
        "fue",
        "fueron",
        "ha",
        "hace",
        "hacer",
        "han",
        "has",
        "hasta",
        "hay",
        "he",
        "la",
        "las",
        "le",
        "les",
        "lo",
        "los",
        "mas",
        "me",
        "mi",
        "mis",
        "mucho",
        "muy",
        "nada",
        "ni",
        "no",
        "nos",
        "nosotros",
        "o",
        "otra",
        "otro",
        "para",
        "pero",
        "poco",
        "por",
        "porque",
        "que",
        "quien",
        "se",
        "ser",
        "si",
        "sin",
        "sobre",
        "son",
        "su",
        "sus",
        "tambien",
        "tan",
        "tanto",
        "te",
        "tenemos",
        "tener",
        "tengo",
        "tiene",
        "tienen",
        "todo",
        "todos",
        "tu",
        "tus",
        "un",
        "una",
        "uno",
        "unos",
        "usted",
        "ustedes",
        "va",
        "vez",
        "y",
        "ya",
        "yo",
        "gracias",
        "hola",
        "favor",
        "buen",
        "buena",
        "bueno",
        "muy",
        "mucho",
        "hoy",
        "ayer",
        "nombre",
        "llamo",
        "cedula",
        "telefono",
        "celular",
        "correo",
        "vivo",
        "solo",
    ]
)
_TOKEN_RE = re.compile(r"[a-zñ]+")
_MASK_RE = re.compile(r"\[[^\]]*\]")


def _fold(text: str) -> str:
    """Minúsculas sin tildes (conserva la ñ) para contar palabras de forma estable."""
    text = _MASK_RE.sub(" ", text.lower()).replace("ñ", "\0")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.replace("\0", "ñ")


def keywords(text: str) -> set[str]:
    """Palabras con significado de un comentario (sin vacías ni datos enmascarados)."""
    return {
        token
        for token in _TOKEN_RE.findall(_fold(text))
        if len(token) >= 4 and token not in STOPWORDS
    }


@dataclass(frozen=True)
class Driver:
    word: str
    count: int
    percent: float
    lift: float
    p_value: float


def fisher_greater(focus_hits: int, focus_total: int, other_hits: int, other_total: int) -> float:
    """Prueba exacta de Fisher de una cola: ¿la palabra es más frecuente en el grupo?

    Devuelve P(X >= focus_hits) con X hipergeométrica: la probabilidad de ver al
    menos esa concentración en el grupo si la palabra se repartiera al azar.
    """
    values = (focus_hits, focus_total, other_hits, other_total)
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in values):
        raise ValueError("Los conteos deben ser enteros no negativos")
    if focus_hits > focus_total or other_hits > other_total:
        raise ValueError("Los aciertos no pueden superar el total del grupo")
    population = focus_total + other_total
    successes = focus_hits + other_hits
    if population == 0:
        return 1.0
    # Antes se sumaban combinatorias con enteros gigantes (math.comb), que con
    # miles de comentarios tardaba segundos (issue #9). Ahora cada término sale
    # de lgamma o de la razón con el vecino, en coma flotante. Para no perder
    # precisión se suma siempre la cola que se aleja de la moda (la pequeña):
    # mismo p-valor hasta el redondeo (~1e-12 relativo).
    k, n, rest = successes, focus_total, population - successes
    support_low = max(0, n - rest)
    lower = max(focus_hits, support_low)
    upper = min(k, n)
    if lower > upper:
        return 0.0
    mode = (n + 1) * (k + 1) // (population + 2)

    def pmf(x: int) -> float:
        return math.exp(_log_comb(k, x) + _log_comb(rest, n - x) - _log_comb(population, n))

    if lower >= mode:  # cola superior: los términos decrecen al subir
        term = total = pmf(lower)
        for x in range(lower, upper):
            term *= (k - x) * (n - x) / ((x + 1) * (rest - n + x + 1))
            total += term
            if term <= total * 1e-17:
                break
        return min(1.0, total)
    # cola inferior P(X < lower): los términos decrecen al bajar
    tail = 0.0
    if lower > support_low:
        term = tail = pmf(lower - 1)
        for x in range(lower - 1, support_low, -1):
            term *= x * (rest - n + x) / ((k - x + 1) * (n - x + 1))
            tail += term
            if term <= tail * 1e-17:
                break
    return min(1.0, max(0.0, 1.0 - tail))


def _log_comb(n: int, k: int) -> float:
    """Logaritmo natural de C(n, k) para 0 <= k <= n."""
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def _drivers(
    focus: Sequence[set[str]],
    contrast: Sequence[set[str]],
    *,
    limit: int = DRIVER_LIMIT,
    min_sample: int = MIN_DRIVER_SAMPLE,
    alpha: float = DRIVER_ALPHA,
) -> list[Driver]:
    """Palabras significativamente más frecuentes en ``focus`` que en el resto.

    Guardas para no confundir una anécdota con un patrón:

    - el grupo necesita al menos ``min_sample`` comentarios;
    - la palabra debe repetirse al menos dos veces;
    - la prueba exacta de Fisher de una cola debe dar ``p < alpha``.
    """
    if len(focus) < min_sample:
        return []
    focus_counts = Counter(word for words in focus for word in words)
    contrast_counts = Counter(word for words in contrast for word in words)
    n_focus, n_contrast = len(focus), len(contrast)
    min_count = 2
    candidates: list[Driver] = []
    for word, count in focus_counts.items():
        if count < min_count:
            continue
        share_focus = count / n_focus
        share_contrast = contrast_counts.get(word, 0) / n_contrast if n_contrast else 0.0
        if share_focus <= share_contrast:
            continue
        p_value = fisher_greater(count, n_focus, contrast_counts.get(word, 0), n_contrast)
        if p_value >= alpha:
            continue
        smoothed_contrast = (contrast_counts.get(word, 0) + 0.5) / (n_contrast + 1)
        lift = share_focus / smoothed_contrast
        candidates.append(
            Driver(
                word=word,
                count=count,
                percent=_percent(count, n_focus),
                lift=round(lift, 2),
                p_value=round(p_value, 4),
            )
        )
    candidates.sort(key=lambda d: (d.p_value, -d.count, d.word))
    return candidates[:limit]


# --------------------------------------------------------------------------- tendencia


@dataclass(frozen=True)
class TrendPoint:
    day: date
    total: int
    promoters: int
    detractors: int

    @property
    def index(self) -> int:
        return _nps_index(self.promoters, self.detractors, self.total)

    @property
    def label(self) -> str:
        months = (
            "ene",
            "feb",
            "mar",
            "abr",
            "may",
            "jun",
            "jul",
            "ago",
            "sep",
            "oct",
            "nov",
            "dic",
        )
        return f"{self.day.day} {months[self.day.month - 1]}"


def _local_day(value: str) -> date | None:
    parsed = _parse_iso(value)
    return parsed.astimezone().date() if parsed else None


def _trend(rows: Iterable[tuple[StoredAnalysis, NpsClass]], *, days: int) -> list[TrendPoint]:
    buckets: dict[date, Counter[str]] = {}
    for stored, nps in rows:
        day = _local_day(stored.created_at)
        if day is None:
            continue
        bucket = buckets.setdefault(day, Counter())
        bucket["total"] += 1
        bucket[nps.value] += 1
    ordered = sorted(buckets.items())[-days:]
    return [
        TrendPoint(
            day=day,
            total=counts["total"],
            promoters=counts[NpsClass.PROMOTER.value],
            detractors=counts[NpsClass.DETRACTOR.value],
        )
        for day, counts in ordered
    ]


# --------------------------------------------------------------------------- reporte


def _percent(part: int, whole: int) -> float:
    return round(part * 100 / whole, 1) if whole else 0.0


def _nps_index(promoters: int, detractors: int, total: int) -> int:
    if not total:
        return 0
    return round((promoters - detractors) * 100 / total)


def nps_margin(promoters: int, detractors: int, total: int) -> float:
    """Margen de error al 95% del índice, en puntos (aproximación normal).

    Var(NPS) = (p_P + p_D - (p_P - p_D)²) / n, con p en proporción.
    """
    if total <= 0:
        return 0.0
    p_p, p_d = promoters / total, detractors / total
    variance = max(p_p + p_d - (p_p - p_d) ** 2, 0.0) / total
    return round(Z_95 * math.sqrt(variance) * 100, 1)


def nps_zone(index: int) -> tuple[str, str]:
    """Clave y lectura de la zona del índice, al estilo de la escala NPS."""
    if index >= 50:
        return "excellent", "Excelente: la relación genera recomendación activa."
    if index >= 20:
        return "good", "Saludable: más clientes recomiendan de los que critican."
    if index >= 0:
        return "fragile", "Frágil: el balance es positivo pero cualquier crisis lo voltea."
    return "critical", "En rojo: hay más voces críticas que recomendaciones."


@dataclass(frozen=True)
class RelationshipReport:
    total: int
    promoters: int
    passives: int
    detractors: int
    index: int
    zone: str
    zone_reading: str
    segments: list[Segment]
    closed_loop: ClosedLoop
    pain_drivers: list[Driver]
    loyalty_drivers: list[Driver]
    trend: list[TrendPoint]
    detractor_emotions: list[tuple[str, int, float]]
    readings: list[str] = field(default_factory=list)
    index_margin: float = 0.0
    driver_min_sample: int = MIN_DRIVER_SAMPLE

    @property
    def small_sample(self) -> bool:
        return self.total < SMALL_SAMPLE

    @property
    def index_low(self) -> int:
        return max(-100, round(self.index - self.index_margin))

    @property
    def index_high(self) -> int:
        return min(100, round(self.index + self.index_margin))

    @property
    def has_data(self) -> bool:
        return self.total > 0

    @property
    def promoter_percent(self) -> float:
        return _percent(self.promoters, self.total)

    @property
    def passive_percent(self) -> float:
        return _percent(self.passives, self.total)

    @property
    def detractor_percent(self) -> float:
        return _percent(self.detractors, self.total)


def _readings(
    *,
    total: int,
    index: int,
    segments: Mapping[str, int],
    loop: ClosedLoop,
    pain: Sequence[Driver],
    loyalty: Sequence[Driver],
    trend: Sequence[TrendPoint],
) -> list[str]:
    """Lecturas ejecutivas en lenguaje natural, ordenadas por impacto."""
    notes: list[str] = []
    if loop.open:
        noun = "detractor sigue" if loop.open == 1 else "detractores siguen"
        notes.append(
            f"{loop.open} {noun} sin revisión ni respuesta: es el frente que más valor protege hoy."
        )
    elif loop.detractors:
        notes.append("Todos los detractores ya tuvieron atención humana: el ciclo está cerrado.")
    if pain:
        top = pain[0]
        notes.append(
            f"«{top.word}» aparece en el {top.percent:g}% de las voces críticas, "
            f"más que en el resto (Fisher p = {top.p_value:.3f}): "
            "es el primer punto de dolor a investigar."
        )
    if len(trend) >= 2:
        last, previous = trend[-1], trend[:-1]
        weighted = sum(p.index * p.total for p in previous) / sum(p.total for p in previous)
        delta = round(last.index - weighted)
        if abs(delta) >= 10:
            direction = "sube" if delta > 0 else "cae"
            notes.append(
                f"El índice {direction} {abs(delta)} puntos el {last.label} "
                "frente al promedio de los días anteriores."
            )
    ambassadors = segments.get("ambassadors", 0)
    if ambassadors:
        noun = "embajador listo" if ambassadors == 1 else "embajadores listos"
        hook = f" Lo que más valoran: «{loyalty[0].word}»." if loyalty else ""
        notes.append(f"{ambassadors} {noun} para pedir reseña o referido.{hook}")
    if total and not notes:
        notes.append(f"Índice emocional en {index:+d} con {total} comentarios analizados.")
    return notes[:4]


def build_report(
    history: Iterable[StoredAnalysis],
    deliveries: Mapping[str, Sequence[EmailDelivery]] | None = None,
    *,
    trend_days: int = TREND_DAYS,
) -> RelationshipReport:
    """Construye el Radar de Relación a partir del historial guardado."""
    deliveries = deliveries or {}
    rows = [(stored, classify_nps(stored.analysis)) for stored in history]
    total = len(rows)
    by_class = Counter(nps for _, nps in rows)
    promoters = by_class[NpsClass.PROMOTER]
    passives = by_class[NpsClass.PASSIVE]
    detractors = by_class[NpsClass.DETRACTOR]
    index = _nps_index(promoters, detractors, total)
    zone, zone_reading = nps_zone(index)

    segment_counts = Counter(_segment_key(stored.analysis, nps) for stored, nps in rows)
    segments = [
        Segment(
            key=key,
            name=name,
            tagline=tagline,
            count=segment_counts[key],
            percent=_percent(segment_counts[key], total),
            play=play,
            href=href,
        )
        for key, name, tagline, play, href in SEGMENT_DEFINITIONS
    ]

    detractor_rows = [stored for stored, nps in rows if nps is NpsClass.DETRACTOR]
    loop = _closed_loop(detractor_rows, deliveries)

    words = {
        NpsClass.PROMOTER: [keywords(s.analysis.text) for s, n in rows if n is NpsClass.PROMOTER],
        NpsClass.DETRACTOR: [keywords(s.analysis.text) for s in detractor_rows],
    }
    others_than_detractors = [
        keywords(s.analysis.text) for s, n in rows if n is not NpsClass.DETRACTOR
    ]
    others_than_promoters = [
        keywords(s.analysis.text) for s, n in rows if n is not NpsClass.PROMOTER
    ]
    pain = _drivers(words[NpsClass.DETRACTOR], others_than_detractors)
    loyalty = _drivers(words[NpsClass.PROMOTER], others_than_promoters)

    trend = _trend(rows, days=trend_days)

    emotion_counts = Counter(s.analysis.emotion for s in detractor_rows)
    detractor_emotions = [
        (emotion.label_es, count, _percent(count, detractors))
        for emotion, count in emotion_counts.most_common()
    ]

    readings = _readings(
        total=total,
        index=index,
        segments=segment_counts,
        loop=loop,
        pain=pain,
        loyalty=loyalty,
        trend=trend,
    )

    return RelationshipReport(
        total=total,
        promoters=promoters,
        passives=passives,
        detractors=detractors,
        index=index,
        zone=zone,
        zone_reading=zone_reading,
        segments=segments,
        closed_loop=loop,
        pain_drivers=pain,
        loyalty_drivers=loyalty,
        trend=trend,
        detractor_emotions=detractor_emotions,
        readings=readings,
        index_margin=nps_margin(promoters, detractors, total),
    )


# --------------------------------------------------------------------------- valor en riesgo


@dataclass(frozen=True)
class ValueAtRisk:
    """Simulación de ingresos expuestos; todos los supuestos los pone el usuario."""

    customer_value: float
    churn_rate: float
    reach: int
    customers_at_risk: int
    amount_at_risk: float
    amount_unattended: float


def value_at_risk(
    *,
    detractors: int,
    open_detractors: int,
    customer_value: float,
    churn_rate: float,
    reach: int = 1,
) -> ValueAtRisk:
    """Ingresos en juego si los detractores se van, según los supuestos dados.

    - ``customer_value``: valor anual de un cliente (moneda local).
    - ``churn_rate``: probabilidad de fuga de un detractor (0-1).
    - ``reach``: clientes representados por cada comentario (1 = solo quien escribe).
    """
    for name, value in (("detractors", detractors), ("open_detractors", open_detractors)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} debe ser un entero no negativo")
    if open_detractors > detractors:
        raise ValueError("open_detractors no puede superar detractors")
    if isinstance(customer_value, bool) or not isinstance(customer_value, (int, float)):
        raise ValueError("customer_value debe ser numérico")
    if not math.isfinite(customer_value) or customer_value < 0:
        raise ValueError("customer_value debe ser un número no negativo")
    if isinstance(churn_rate, bool) or not isinstance(churn_rate, (int, float)):
        raise ValueError("churn_rate debe ser numérico")
    if not 0.0 <= churn_rate <= 1.0:
        raise ValueError("churn_rate debe estar entre 0 y 1")
    if isinstance(reach, bool) or not isinstance(reach, int) or reach < 1:
        raise ValueError("reach debe ser un entero mayor o igual a 1")

    customers = detractors * reach
    amount = customers * customer_value * churn_rate
    unattended = open_detractors * reach * customer_value * churn_rate
    return ValueAtRisk(
        customer_value=float(customer_value),
        churn_rate=float(churn_rate),
        reach=reach,
        customers_at_risk=customers,
        amount_at_risk=round(amount, 2),
        amount_unattended=round(unattended, 2),
    )
