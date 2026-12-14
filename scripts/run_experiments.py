"""Ejecuta y registra los experimentos de urgencia en MLflow.

Tres configuraciones comparables sobre la misma muestra sintética etiquetada:
baseline (0,70), conservadora (0,85) y sensible (0,55). El script registra
parámetros, métricas, artefactos y, si el registro está disponible, un modelo
pyfunc con alias ``candidate``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.models import infer_signature

from emoscope.config import Settings
from emoscope.evaluation import (
    EMOTION_LABELS,
    SENTIMENT_LABELS,
    EvaluationResult,
    evaluate,
    load_eval_rows,
    select_candidate,
)
from emoscope.inference import DemoAnalyzer
from emoscope.mlflow_model import EmoscopePyfunc

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "data" / "evaluation" / "comments_labeled.csv"
DEFAULT_OUTPUT = ROOT / "docs" / "experiments"
EXPERIMENT = "emoscope-urgency-v1"
REGISTERED_MODEL = "emoscope-analyzer"

CONFIGS = [
    ("baseline-070", 0.70, 0.70),
    ("sensible-055", 0.55, 0.55),
    ("conservadora-085", 0.85, 0.85),
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() or "sin-commit"


def _confusion_png(
    matrix: dict[str, dict[str, int]], labels: tuple[str, ...], title: str, path: Path
) -> None:
    values = [[matrix[expected][actual] for actual in labels] for expected in labels]
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    image = ax.imshow(values, cmap="Reds")
    ax.set_xticks(range(len(labels)), labels)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicción")
    ax.set_ylabel("Etiqueta real")
    ax.set_title(title)
    for row in range(len(labels)):
        for col in range(len(labels)):
            ax.text(col, row, values[row][col], ha="center", va="center", color="#191512")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def _comparison_chart(frame: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    metrics = ["urgent_recall", "urgent_precision", "urgent_f1"]
    frame.plot.bar(x="run", y=metrics, ax=axes[0], color=["#8A1428", "#D2A79B", "#D84A1F"])
    axes[0].set_title("Urgencia por run")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_ylabel("valor")
    axes[0].legend(loc="lower right", frameon=False, fontsize=8)
    frame.plot.bar(x="run", y=["latency_p95_ms"], ax=axes[1], color="#24575B", legend=False)
    axes[1].set_title("Latencia p95 (ms)")
    axes[1].set_ylabel("ms")
    for axis in axes:
        axis.tick_params(axis="x", rotation=12)
        axis.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def _save_run_artifacts(
    name: str,
    result: EvaluationResult,
    output: Path,
) -> dict[str, str]:
    run_dir = output / name
    run_dir.mkdir(parents=True, exist_ok=True)
    predictions = pd.DataFrame(
        [
            {
                "id": row.id,
                "text": row.text,
                "true_sentiment": row.true_sentiment,
                "pred_sentiment": row.pred_sentiment,
                "true_emotion": row.true_emotion,
                "pred_emotion": row.pred_emotion,
                "true_urgent": row.true_urgent,
                "pred_urgent": row.pred_urgent,
                "latency_ms": row.latency_ms,
                "channel": row.channel,
                "customer_type": row.customer_type,
            }
            for row in result.predictions
        ]
    )
    predictions.to_csv(run_dir / "predictions.csv", index=False)
    pd.DataFrame(result.subgroup_metrics).to_csv(run_dir / "subgroups.csv", index=False)
    (run_dir / "metrics.json").write_text(
        json.dumps(result.metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _confusion_png(
        result.sentiment_confusion,
        SENTIMENT_LABELS,
        f"Sentimiento · {name}",
        run_dir / "confusion_sentiment.png",
    )
    _confusion_png(
        result.emotion_confusion,
        EMOTION_LABELS,
        f"Emoción · {name}",
        run_dir / "confusion_emotion.png",
    )
    return {
        "predictions": str(run_dir / "predictions.csv"),
        "subgroups": str(run_dir / "subgroups.csv"),
        "metrics": str(run_dir / "metrics.json"),
        "confusion_sentiment": str(run_dir / "confusion_sentiment.png"),
        "confusion_emotion": str(run_dir / "confusion_emotion.png"),
    }


def main() -> None:
    """Ejecuta los tres runs, selecciona candidato y registra el modelo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tracking-uri",
        default=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5050"),
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--no-register", action="store_true")
    args = parser.parse_args()

    mlflow.set_tracking_uri(args.tracking_uri)
    try:
        experiment = mlflow.set_experiment(EXPERIMENT)
        experiment_id = str(experiment.experiment_id)
    except Exception as exc:
        raise SystemExit(
            "No puedo contactar MLflow. Inicia `make mlflow` y revisa "
            f"MLFLOW_TRACKING_URI={args.tracking_uri}. Detalle: {exc}"
        ) from exc

    rows = load_eval_rows(args.dataset)
    dataset_hash = _sha256(args.dataset)
    commit = _git_commit()
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)

    results: list[tuple[str, EvaluationResult, str]] = []
    for name, emotion_threshold, sentiment_threshold in CONFIGS:
        settings = Settings(
            model_mode="demo",
            urgent_emotion_threshold=emotion_threshold,
            urgent_sentiment_threshold=sentiment_threshold,
        )
        result = evaluate(DemoAnalyzer(), rows, settings)
        artifacts = _save_run_artifacts(name, result, output)
        with mlflow.start_run(run_name=name) as run:
            mlflow.log_params(
                {
                    "analyzer": "demo-lexicon",
                    "model_version": "demo-lexicon-0.1",
                    "emotion_threshold": emotion_threshold,
                    "sentiment_threshold": sentiment_threshold,
                    "dataset_rows": len(rows),
                    "dataset_sha256": dataset_hash[:16],
                    "git_commit": commit,
                }
            )
            mlflow.set_tags(
                {
                    "stage": "evaluation",
                    "dataset": "synthetic-comments-v1",
                    "task": "sentiment-emotion-urgency",
                }
            )
            mlflow.log_metrics(result.metrics)
            mlflow.log_artifact(str(args.dataset), artifact_path="data")
            for artifact in artifacts.values():
                mlflow.log_artifact(artifact)
            mlflow.log_artifact(str(ROOT / "docs" / "MODEL_CARD.md"), artifact_path="docs")
            results.append((name, result, run.info.run_id))

    config_by_name = {name: (emotion, sentiment) for name, emotion, sentiment in CONFIGS}
    frame = pd.DataFrame(
        [
            {
                "run": name,
                "emotion_threshold": config_by_name[name][0],
                "sentiment_threshold": config_by_name[name][1],
                **result.metrics,
                "run_id": run_id,
                "experiment_id": experiment_id,
            }
            for name, result, run_id in results
        ]
    )
    frame.to_csv(output / "comparison.csv", index=False)
    _comparison_chart(frame, output / "comparison.png")

    best_name, best_result, meets_recall = select_candidate(
        [(name, result) for name, result, _ in results]
    )
    best_run_id = next(run_id for name, _, run_id in results if name == best_name)
    best_thresholds = next((e, s) for name, e, s in CONFIGS if name == best_name)
    justification = (
        f"Se elige {best_name} con umbrales {best_thresholds[0]:.2f}/{best_thresholds[1]:.2f}: "
        f"recall urgente {best_result.metrics['urgent_recall']:.3f}, "
        f"precisión {best_result.metrics['urgent_precision']:.3f}, "
        f"F1 urgente {best_result.metrics['urgent_f1']:.3f}, "
        f"p95 {best_result.metrics['latency_p95_ms']:.2f} ms. "
        + (
            "Cumple el recall objetivo."
            if meets_recall
            else "No alcanza el recall objetivo 0,85; se documenta como limitación."
        )
    )
    candidate = {
        "run_name": best_name,
        "run_id": best_run_id,
        "experiment_id": experiment_id,
        "thresholds": {"emotion": best_thresholds[0], "sentiment": best_thresholds[1]},
        "metrics": best_result.metrics,
        "meets_urgent_recall": meets_recall,
        "justification": justification,
    }
    (output / "candidate.json").write_text(
        json.dumps(candidate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    table_columns = [
        "run",
        "urgent_recall",
        "urgent_precision",
        "urgent_f1",
        "sentiment_macro_f1",
        "emotion_macro_f1",
        "latency_p95_ms",
    ]
    table = frame[table_columns]
    lines = [
        "| " + " | ".join(table_columns) + " |",
        "|" + "|".join(["---"] * len(table_columns)) + "|",
    ]
    for _, row in table.iterrows():
        lines.append("| " + " | ".join(str(row[column]) for column in table_columns) + " |")
    (output / "comparison.md").write_text(
        "# Comparación de runs — EmoScope\n\n"
        + "\n".join(lines)
        + f"\n\n**Candidato:** `{best_name}`\n\n{justification}\n",
        encoding="utf-8",
    )

    client = MlflowClient()
    client.set_tag(best_run_id, "candidate", "true")
    client.set_tag(best_run_id, "candidate_reason", justification)

    with mlflow.start_run(run_id=best_run_id):
        mlflow.log_artifact(str(output / "comparison.png"))
        mlflow.log_artifact(str(output / "candidate.json"))
        if not args.no_register:
            example = pd.DataFrame({"text": ["Pésimo servicio, estoy enojado y nadie atiende."]})
            pyfunc = EmoscopePyfunc(
                emotion_threshold=best_thresholds[0],
                sentiment_threshold=best_thresholds[1],
            )
            output_example = pyfunc.predict(None, example)
            signature = infer_signature(example, output_example)
            try:
                model_info = mlflow.pyfunc.log_model(
                    name="model",
                    python_model=pyfunc,
                    signature=signature,
                    input_example=example,
                    registered_model_name=REGISTERED_MODEL,
                )
                version = getattr(model_info, "registered_model_version", None)
                if version:
                    client.set_registered_model_alias(REGISTERED_MODEL, "candidate", version)
                    client.set_registered_model_alias(REGISTERED_MODEL, "Production", version)
                    client.set_model_version_tag(
                        REGISTERED_MODEL,
                        str(version),
                        "validation",
                        "recall-objetivo" if meets_recall else "no-alcanza-recall",
                    )
                    client.set_model_version_tag(
                        REGISTERED_MODEL,
                        str(version),
                        "deployment",
                        "academic-demo",
                    )
                    candidate["model_version"] = str(version)
                    (output / "candidate.json").write_text(
                        json.dumps(candidate, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                    )
            except Exception as exc:  # pragma: no cover - depende del registry
                print(f"Modelo no registrado: {exc}")

    print(frame[["run", "urgent_recall", "urgent_precision", "urgent_f1"]].to_string(index=False))
    print(f"Candidato: {best_name} -> {output / 'candidate.json'}")


if __name__ == "__main__":
    main()
