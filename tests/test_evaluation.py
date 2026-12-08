"""Pruebas de la lógica de evaluación usada por MLflow."""

from __future__ import annotations

from pathlib import Path

import pytest

from emoscope.config import Settings
from emoscope.evaluation import (
    EMOTION_LABELS,
    SENTIMENT_LABELS,
    EvalRow,
    evaluate,
    load_eval_rows,
    macro_f1,
    select_candidate,
)
from emoscope.inference import DemoAnalyzer

DATASET = Path(__file__).resolve().parents[1] / "data" / "evaluation" / "comments_labeled.csv"


class TestMacroF1:
    """Métricas macro sin dependencias externas."""

    def test_perfect(self):
        assert macro_f1(["POS", "NEG"], ["POS", "NEG"], SENTIMENT_LABELS) == pytest.approx(2 / 3)

    def test_all_wrong(self):
        assert macro_f1(["POS", "NEG"], ["NEG", "POS"], SENTIMENT_LABELS) == 0.0

    def test_empty_labels_are_zero(self):
        assert macro_f1(["joy"], ["joy"], EMOTION_LABELS) == pytest.approx(1 / 7)


class TestDataset:
    """Carga y validación de la muestra etiquetada."""

    def test_load_and_count(self):
        rows = load_eval_rows(DATASET)
        assert len(rows) == 60
        assert {row.sentiment for row in rows} == {"POS", "NEU", "NEG"}
        assert {row.emotion for row in rows} <= set(EMOTION_LABELS)

    def test_invalid_label(self):
        with pytest.raises(ValueError, match="Sentimiento inválido"):
            EvalRow("1", "texto", "ALEGRE", "joy", False, "web", "nuevo")

    def test_unknown_column(self, tmp_path):
        path = tmp_path / "bad.csv"
        path.write_text("id,text,sentiment\n1,Hola,POS\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Faltan columnas"):
            load_eval_rows(path)


class TestEvaluate:
    """Evaluación, subgrupos y selección de candidato."""

    def test_demo_result_has_metrics_and_subgroups(self):
        rows = load_eval_rows(DATASET)
        settings = Settings(
            model_mode="demo",
            urgent_emotion_threshold=0.70,
            urgent_sentiment_threshold=0.70,
        )
        result = evaluate(DemoAnalyzer(), rows, settings)
        assert result.metrics["samples"] == 60
        assert 0.0 <= result.metrics["urgent_recall"] <= 1.0
        assert 0.0 <= result.metrics["urgent_precision"] <= 1.0
        assert len(result.predictions) == 60
        assert result.subgroup_metrics
        assert result.sentiment_confusion["POS"]["POS"] >= 0
        assert result.emotion_confusion["joy"]["joy"] >= 0

    def test_select_candidate_prefers_recall(self):
        rows = load_eval_rows(DATASET)
        baseline = evaluate(
            DemoAnalyzer(),
            rows,
            Settings(
                model_mode="demo", urgent_emotion_threshold=0.70, urgent_sentiment_threshold=0.70
            ),
        )
        sensitive = evaluate(
            DemoAnalyzer(),
            rows,
            Settings(
                model_mode="demo", urgent_emotion_threshold=0.55, urgent_sentiment_threshold=0.55
            ),
        )
        name, chosen, meets = select_candidate([("baseline", baseline), ("sensitive", sensitive)])
        assert name == "sensitive"
        assert chosen is sensitive
        assert meets is False


def test_evaluate_redacts_text_before_artifact():
    settings = Settings(model_mode="demo")
    rows = [EvalRow("1", "Escribe a ana@example.com", "NEU", "others", False, "web", "nuevo")]
    result = evaluate(DemoAnalyzer(), rows, settings)
    assert "[EMAIL]" in result.predictions[0].text
    assert "ana@example.com" not in result.predictions[0].text
