"""Benchmark reproducible del Radar de Relación (issue #9).

Siembra una base SQLite temporal con análisis sintéticos (semilla fija,
fechas repartidas en 120 días) y mide:

- la página ``/relacionamiento`` completa (periodo «Todo» y «30 días»);
- el desglose: leer el historial, ``build_report`` y ``detect_spike``.

Escribe ``docs/experiments/radar-benchmark/{README.md,metrics.json}``. Los
tiempos dependen de la máquina; el informe registra Python, SQLite y SO.

Uso:
    uv run python scripts/benchmark_radar.py
    uv run python scripts/benchmark_radar.py --sizes 300 1000 5000 --repeats 5
    uv run python scripts/benchmark_radar.py --baseline antes.json   # agrega columna «antes»
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import sqlite3
import statistics
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from emoscope.api import create_app
from emoscope.config import Settings
from emoscope.domain import Emotion, Sentiment
from emoscope.inference import DemoAnalyzer
from emoscope.insights.alerts import detect_spike
from emoscope.insights.relationship import build_report
from emoscope.repository import AnalysisRepository

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "experiments" / "radar-benchmark"
DEFAULT_SIZES = (300, 1000, 5000)
SPAN_DAYS = 120
WORDS = (
    "atención",
    "asesor",
    "entrega",
    "factura",
    "cobro",
    "reembolso",
    "aplicación",
    "pago",
    "envío",
    "caja",
    "fila",
    "llamada",
    "queja",
    "garantía",
    "producto",
    "precio",
    "tienda",
    "puntos",
    "tarjeta",
    "cuenta",
    "contraseña",
    "excelente",
    "pésimo",
    "rápido",
    "lento",
    "amable",
    "grosero",
    "roto",
    "tarde",
    "gracias",
    "nunca",
    "siempre",
    "demora",
    "devolución",
    "cliente",
    "servicio",
    "soporte",
    "chat",
    "correo",
    "pedido",
    "descuento).split(",
)


TONE_WORDS = {
    Sentiment.POS: ("excelente", "amable", "rápido", "gracias"),
    Sentiment.NEG: ("pésimo", "grosero", "demora", "nunca"),
}


def seed_database(path: Path, n: int, *, seed: int = 7) -> None:
    """Crea la base con ``n`` análisis sintéticos y deterministas."""
    AnalysisRepository(path).close()  # crea el esquema
    rng = random.Random(seed)
    now = datetime.now(UTC)
    sentiments, emotions = list(Sentiment), list(Emotion)
    rows = []
    for i in range(n):
        sentiment = rng.choice(sentiments)
        words = rng.choices(WORDS, k=rng.randint(4, 12))
        # Un poco de señal para que los drivers (Fisher) trabajen como en datos reales.
        words += rng.choices(TONE_WORDS.get(sentiment, ()), k=2 if sentiment in TONE_WORDS else 0)
        rows.append(
            (
                f"bench-{i}",
                " ".join(words),
                sentiment.value,
                round(rng.uniform(0.34, 0.99), 3),
                rng.choice(emotions).value,
                round(rng.uniform(0.2, 0.99), 3),
                int(rng.random() < 0.1),
                "",
                "bench",
                (now - timedelta(days=rng.random() * SPAN_DAYS)).isoformat(),
                int(rng.random() < 0.3),
            )
        )
    with sqlite3.connect(path) as connection:
        connection.executemany(
            "INSERT INTO analyses (id, text, sentiment, sentiment_score, emotion, "
            "emotion_score, urgent, urgency_reason, model_version, created_at, reviewed) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
    connection.close()


def _median_ms(action: Callable[[], object], repeats: int) -> float:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        action()
        samples.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(samples), 1)


def measure(n: int, *, repeats: int, seed: int = 7) -> dict[str, float | int]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bench.sqlite3"
        seed_database(path, n, seed=seed)
        repository = AnalysisRepository(path)
        settings = Settings(
            model_mode="demo", database_path=str(path), email_enabled=False, resend_api_key=""
        )
        app = create_app(settings=settings, analyzer=DemoAnalyzer(), repository=repository)
        with TestClient(app) as client:
            assert client.get("/relacionamiento").status_code == 200  # calentamiento
            page_all = _median_ms(lambda: client.get("/relacionamiento?periodo=todo"), repeats)
            page_30 = _median_ms(lambda: client.get("/relacionamiento?periodo=30"), repeats)
        history = list(repository.iter_all())
        result = {
            "n": n,
            "page_all_ms": page_all,
            "page_30d_ms": page_30,
            "load_ms": _median_ms(lambda: list(repository.iter_all()), repeats),
            "build_report_ms": _median_ms(lambda: build_report(history), repeats),
            "detect_spike_ms": _median_ms(lambda: detect_spike(history), repeats),
        }
        repository.close()
    return result


def render_report(data: dict) -> str:
    env = data["environment"]
    baseline = {r["n"]: r for r in data.get("baseline", [])}
    lines = [
        "# Benchmark del Radar de Relación",
        "",
        f"- Entorno: Python {env['python']}, SQLite {env['sqlite']}, {env['platform']}.",
        f"- Datos: sintéticos, semilla {data['seed']}, fechas en {SPAN_DAYS} días; "
        f"mediana de {data['repeats']} repeticiones tras un calentamiento.",
        "- Reproducir: `uv run python scripts/benchmark_radar.py`.",
        "",
        "## Página `/relacionamiento` (ms)",
        "",
    ]
    if baseline:
        lines += [
            f"Columna «antes»: {data.get('baseline_label', 'corrida anterior')}.",
            "",
            "| Análisis | Todo (antes) | Todo | 30 días (antes) | 30 días |",
            "|---:|---:|---:|---:|---:|",
        ]
        for r in data["results"]:
            b = baseline.get(r["n"], {})
            lines.append(
                f"| {r['n']} | {b.get('page_all_ms', '—')} | {r['page_all_ms']} "
                f"| {b.get('page_30d_ms', '—')} | {r['page_30d_ms']} |"
            )
    else:
        lines += ["| Análisis | Todo | 30 días |", "|---:|---:|---:|"]
        for r in data["results"]:
            lines.append(f"| {r['n']} | {r['page_all_ms']} | {r['page_30d_ms']} |")
    lines += [
        "",
        "## Desglose (ms)",
        "",
        "| Análisis | Leer historial | `build_report` | `detect_spike` |",
        "|---:|---:|---:|---:|",
    ]
    for r in data["results"]:
        lines.append(
            f"| {r['n']} | {r['load_ms']} | {r['build_report_ms']} | {r['detect_spike_ms']} |"
        )
    lines += [
        "",
        "## Lectura",
        "",
        "- El cuello de botella era la prueba exacta de Fisher de los drivers: sumaba",
        "  combinatorias con enteros gigantes (`math.comb`) y crecía de forma explosiva.",
        "  Ahora usa `math.lgamma` y la razón entre términos vecinos; el p-valor coincide",
        "  hasta el redondeo de coma flotante y los drivers elegidos son los mismos",
        "  (lo verifica `tests/test_radar_performance.py`).",
        "- Los tiempos varían entre corridas en un portátil (±30 %); compare órdenes de",
        "  magnitud, no décimas.",
        "- Leer el historial desde SQLite es una fracción menor del tiempo; por eso no",
        "  se movieron las agregaciones a SQL: el periodo «Todo» y la alerta de pico",
        "  necesitan todo el historial y la ganancia no compensaría el riesgo de cambiar",
        "  la semántica (días locales, zonas horarias).",
        "- Límite práctico: la página es interactiva hasta unos miles de análisis.",
        "  Si el historial crece a decenas de miles, el siguiente paso es agregar por día",
        "  en SQL y cachear los drivers; se recomienda repetir este benchmark antes.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=list(DEFAULT_SIZES))
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--baseline", type=Path, help="metrics.json de una corrida anterior")
    parser.add_argument("--baseline-label", default="corrida anterior")
    args = parser.parse_args(argv)

    data: dict = {
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(terse=True),
        },
        "seed": args.seed,
        "repeats": args.repeats,
        "results": [measure(n, repeats=args.repeats, seed=args.seed) for n in args.sizes],
    }
    if args.baseline:
        data["baseline"] = json.loads(args.baseline.read_text(encoding="utf-8"))["results"]
        data["baseline_label"] = args.baseline_label
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "metrics.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (args.output_dir / "README.md").write_text(render_report(data), encoding="utf-8", newline="\n")
    for r in data["results"]:
        print(f"n={r['n']}: Todo {r['page_all_ms']} ms · 30 días {r['page_30d_ms']} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
