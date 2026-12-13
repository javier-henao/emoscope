"""Evalúa el proxy de recomendación del Radar de Relación y deja la evidencia en docs/.

Compara la postura (promotor / pasivo / detractor) calculada con las etiquetas
humanas de ``data/evaluation/comments_labeled.csv`` contra la calculada con las
predicciones del modelo. Reporta exactitud, kappa de Cohen, macro F1, sesgo del
índice y un barrido del umbral de promotor (0,50-0,90).

Uso:
    uv run python scripts/evaluate_nps_proxy.py
    uv run python scripts/evaluate_nps_proxy.py --mode transformers   # requiere --extra ml
    uv run --extra experiments python scripts/evaluate_nps_proxy.py \
        --tracking-uri http://127.0.0.1:5050                           # registra en MLflow
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from emoscope.config import Settings
from emoscope.evaluation import load_eval_rows
from emoscope.inference import get_analyzer
from emoscope.insights.proxy_evaluation import NPS_LABELS, ProxyEvaluation, evaluate_proxy

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "data" / "evaluation" / "comments_labeled.csv"
DEFAULT_OUTPUT = ROOT / "docs" / "experiments" / "nps-proxy"
EXPERIMENT = "emoscope-nps-proxy-v1"
KAPPA_TARGET = 0.60


def _label(value: str) -> str:
    return {"promoter": "Promotor", "passive": "Pasivo", "detractor": "Detractor"}[value]


def render_report(result: ProxyEvaluation, dataset: Path) -> str:
    s = result.selected
    verdict = (
        "cumple el objetivo"
        if s.kappa >= KAPPA_TARGET
        else "**no** cumple el objetivo; el Radar debe leerse como orientativo"
    )
    lines = [
        "# Evaluación del proxy de recomendación (Radar de Relación)",
        "",
        f"- Datos: `{dataset.relative_to(ROOT).as_posix()}` ({result.n} comentarios sintéticos).",
        f"- Modelo: `{result.model_version}`.",
        f"- Umbral de promotor evaluado: {s.promoter_min:.2f}.",
        "- Referencia: postura calculada con las etiquetas humanas (confianza 1).",
        "",
        "## Resultado",
        "",
        "| Métrica | Valor |",
        "|---|---:|",
        f"| Exactitud | {s.accuracy:.3f} |",
        f"| Kappa de Cohen | {s.kappa:.3f} |",
        f"| Macro F1 | {s.macro_f1:.3f} |",
        f"| Índice con etiquetas humanas | {s.gold_index:+d} |",
        f"| Índice con predicciones | {s.predicted_index:+d} |",
        f"| Sesgo del índice | {s.index_bias:+d} pts |",
        "",
        f"Objetivo: kappa ≥ {KAPPA_TARGET:.2f} (acuerdo sustancial, Landis y Koch, 1977). "
        f"Con este modelo el proxy {verdict}.",
        "",
        "## Matriz de confusión (filas: etiquetas humanas; columnas: predicción)",
        "",
        "| | " + " | ".join(_label(c) for c in NPS_LABELS) + " |",
        "|---|" + "---:|" * len(NPS_LABELS),
    ]
    for gold in NPS_LABELS:
        cells = " | ".join(str(result.confusion[gold][pred]) for pred in NPS_LABELS)
        lines.append(f"| {_label(gold)} | {cells} |")
    lines += [
        "",
        "## Barrido del umbral de promotor",
        "",
        "| Umbral | Exactitud | Kappa | Macro F1 | Índice predicho | Sesgo |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for p in result.sweep:
        lines.append(
            f"| {p.promoter_min:.2f} | {p.accuracy:.3f} | {p.kappa:.3f} | {p.macro_f1:.3f} "
            f"| {p.predicted_index:+d} | {p.index_bias:+d} |"
        )
    lines += [
        "",
        "## Lectura crítica",
        "",
        "- Esto mide **fidelidad** del proxy a las etiquetas, no **validez externa**: no",
        "  prueba que el proxy coincida con la nota 0-10 de un cliente real.",
        "- El kappa alto está inflado: la muestra sintética se escribió con el mismo",
        "  vocabulario que reconoce el léxico demo (F1 de sentimiento 0,95). Es un piso",
        "  de verificación del pipeline, no una medida de calidad en producción.",
        "- La muestra es sintética y pequeña; el léxico demo concentra la confianza",
        "  positiva en 0,62-0,69, por eso umbrales ≥ 0,70 colapsan los promotores.",
        "  Con RoBERTuito (`--mode transformers`) el barrido debe repetirse.",
        "- Validación externa: `scripts/validate_nps_survey.py` compara el proxy con",
        "  la nota de una encuesta `id,text,nps` (brecha con IC 95 %, kappa y matriz)",
        "  y deja un informe `survey-<ola>.md` por ola en esta carpeta.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--mode", choices=("demo", "transformers"), default="demo")
    parser.add_argument("--tracking-uri", default=None, help="Registra el run en MLflow.")
    args = parser.parse_args()

    analyzer = get_analyzer(Settings(model_mode=args.mode))
    analyzer.load()
    result = evaluate_proxy(load_eval_rows(args.dataset), analyzer)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "metrics.json").write_text(
        json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (args.output_dir / "README.md").write_text(
        render_report(result, args.dataset.resolve()), encoding="utf-8", newline="\n"
    )

    if args.tracking_uri:
        import mlflow

        mlflow.set_tracking_uri(args.tracking_uri)
        mlflow.set_experiment(EXPERIMENT)
        with mlflow.start_run(run_name=f"nps-proxy-{args.mode}"):
            mlflow.log_params(
                {"mode": args.mode, "promoter_min": result.selected.promoter_min, "n": result.n}
            )
            mlflow.log_metrics(
                {
                    "accuracy": result.selected.accuracy,
                    "kappa": result.selected.kappa,
                    "macro_f1": result.selected.macro_f1,
                    "index_bias": float(result.selected.index_bias),
                }
            )
            mlflow.log_artifacts(str(args.output_dir))

    s = result.selected
    print(
        f"Proxy de recomendación ({result.model_version}, n={result.n}, umbral {s.promoter_min:.2f}): "
        f"exactitud {s.accuracy:.3f} · kappa {s.kappa:.3f} · macro F1 {s.macro_f1:.3f} · "
        f"sesgo del índice {s.index_bias:+d} pts"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
