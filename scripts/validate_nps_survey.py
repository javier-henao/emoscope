"""Valida el proxy de recomendación contra una encuesta NPS (``id,text,nps``).

Deja en ``docs/experiments/nps-proxy/`` un informe ``survey-<ola>.md`` y sus
métricas ``survey-<ola>.json``: brecha real - proxy con IC 95 %, kappa de
Cohen, matriz de confusión y metadatos de la ola. Solo escribe agregados y el
SHA-256 del archivo; nunca comentarios ni identificadores.

La encuesta real no se versiona: guárdala fuera de Git (por ejemplo en
``data/``, que está ignorada) y pásala con ``--survey``.

Uso:
    uv run python scripts/validate_nps_survey.py \\
        --survey static/ejemplos/encuesta_nps_demo.csv --wave demo \\
        --collected-from 2026-12-01 --collected-to 2026-12-01 --source-kind sintetica
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

from emoscope.config import Settings
from emoscope.inference import get_analyzer
from emoscope.insights.nps_survey import parse_survey_csv
from emoscope.insights.proxy_evaluation import NPS_LABELS
from emoscope.insights.survey_validation import (
    SMALL_SAMPLE,
    SOURCE_KINDS,
    SurveyValidation,
    SurveyWave,
    validate_survey,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs" / "experiments" / "nps-proxy"
KAPPA_TARGET = 0.60
LABELS = {"promoter": "Promotor", "passive": "Pasivo", "detractor": "Detractor"}


def wave_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValueError("El nombre de la ola debe tener letras o números")
    return slug


def render_report(result: SurveyValidation) -> str:
    w = result.wave
    source = "real" if w.source_kind == "real" else "**sintética** (no es una encuesta real)"
    verdict = (
        "alcanza el objetivo en esta ola"
        if result.kappa >= KAPPA_TARGET
        else "**no** alcanza el objetivo en esta ola; el Radar debe leerse como orientativo"
    )
    lines = [
        f"# Validación del proxy de recomendación con encuesta — ola `{w.name}`",
        "",
        "> El proxy **no es un NPS oficial**. Este informe mide cuánto se parece a la",
        "> nota 0-10 que dieron los mismos clientes.",
        "",
        f"- Fuente: {source}; SHA-256 `{result.source_sha256[:16]}…`.",
        f"- Recolección: {w.collected_from.isoformat()} a {w.collected_to.isoformat()}.",
        f"- Respuestas: {result.n}. Modelo: `{result.model_version}`. "
        f"Umbral de promotor: {result.promoter_min:.2f}.",
        "",
        "## Resultado",
        "",
        "| Métrica | Valor |",
        "|---|---:|",
        f"| Índice con la nota de la encuesta | {result.real_index:+d} |",
        f"| Índice del proxy (texto) | {result.proxy_index:+d} |",
        f"| Brecha (encuesta - proxy) | {result.gap:+.1f} pts |",
        f"| IC 95 % de la brecha | {result.gap_low:+.1f} a {result.gap_high:+.1f} pts |",
        f"| Kappa de Cohen | {result.kappa:.3f} |",
        f"| Exactitud | {result.accuracy:.3f} |",
        "",
        f"Objetivo: kappa ≥ {KAPPA_TARGET:.2f}. El proxy {verdict}.",
        "",
        "## Matriz de confusión (filas: nota de la encuesta; columnas: proxy)",
        "",
        "| | " + " | ".join(LABELS[c] for c in NPS_LABELS) + " |",
        "|---|" + "---:|" * len(NPS_LABELS),
    ]
    for real in NPS_LABELS:
        cells = " | ".join(str(result.confusion[real][p]) for p in NPS_LABELS)
        lines.append(f"| {LABELS[real]} | {cells} |")
    lines += [
        "",
        "## Lectura crítica",
        "",
        "- El IC usa la aproximación normal de diferencias pareadas (nota y texto del",
        "  mismo cliente). Si el intervalo incluye 0, la brecha no es concluyente.",
        "- No corrige el sesgo de quien responde la encuesta ni el de quien escribe.",
    ]
    if result.small_sample:
        lines.append(f"- Muestra pequeña (n < {SMALL_SAMPLE}): el IC es aproximado y muy ancho.")
    if w.source_kind != "real":
        lines.append("- Datos sintéticos: verifican el cálculo, no la validez del proxy.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--survey", type=Path, required=True, help="CSV id,text,nps")
    parser.add_argument("--wave", required=True, help="Nombre de la ola, p. ej. 2026-Q4")
    parser.add_argument("--collected-from", type=date.fromisoformat, required=True)
    parser.add_argument("--collected-to", type=date.fromisoformat, required=True)
    parser.add_argument("--source-kind", choices=SOURCE_KINDS, required=True)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--mode", choices=("demo", "transformers"), default="demo")
    args = parser.parse_args(argv)

    wave = SurveyWave(args.wave, args.collected_from, args.collected_to, args.source_kind)
    settings = Settings(model_mode=args.mode)
    data = args.survey.read_bytes()
    rows = parse_survey_csv(
        data, max_rows=settings.max_batch_rows, max_text_length=settings.max_text_length
    )
    analyzer = get_analyzer(settings)
    analyzer.load()
    result = validate_survey(rows, analyzer, wave, source_sha256=hashlib.sha256(data).hexdigest())

    slug = wave_slug(args.wave)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / f"survey-{slug}.json").write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (args.output_dir / f"survey-{slug}.md").write_text(
        render_report(result), encoding="utf-8", newline="\n"
    )
    print(
        f"Proxy vs encuesta ({wave.name}, {wave.source_kind}, n={result.n}): "
        f"brecha {result.gap:+.1f} pts [IC 95 % {result.gap_low:+.1f}; {result.gap_high:+.1f}] · "
        f"kappa {result.kappa:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
