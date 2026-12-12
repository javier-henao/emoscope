from __future__ import annotations

import json
from pathlib import Path

import pytest

from emoscope.evaluation import EvalRow, load_eval_rows
from emoscope.inference import DemoAnalyzer, RawPrediction
from emoscope.insights.proxy_evaluation import (
    NPS_LABELS,
    cohen_kappa,
    evaluate_proxy,
    gold_class,
)
from emoscope.insights.relationship import NpsClass

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "evaluation" / "comments_labeled.csv"


def _row(row_id, sentiment, emotion, text="Comentario"):
    return EvalRow(row_id, text, sentiment, emotion, False, "web", "nuevo")


class _FixedAnalyzer:
    """Analizador falso que devuelve predicciones fijas por texto."""

    model_version = "fixed"

    def __init__(self, mapping):
        self.mapping = mapping

    def load(self):
        pass

    def predict(self, text):
        sentiment, score, emotion = self.mapping[text]
        return RawPrediction(sentiment, score, emotion, 0.9, "fixed")


class TestCohenKappa:
    def test_perfect_agreement(self):
        assert cohen_kappa(["a", "b", "a"], ["a", "b", "a"], ["a", "b"]) == 1.0

    def test_reference_value(self):
        # Ejemplo clásico: 20 sí-sí, 5 sí-no, 10 no-sí, 15 no-no -> kappa = 0,4
        true = ["si"] * 25 + ["no"] * 25
        pred = ["si"] * 20 + ["no"] * 5 + ["si"] * 10 + ["no"] * 15
        assert cohen_kappa(true, pred, ["si", "no"]) == pytest.approx(0.4)

    def test_chance_agreement_is_zero(self):
        assert cohen_kappa(["a", "b", "a", "b"], ["a", "a", "b", "b"], ["a", "b"]) == 0.0

    def test_single_class_everywhere(self):
        assert cohen_kappa(["a", "a"], ["a", "a"], ["a", "b"]) == 1.0

    @pytest.mark.parametrize(("true", "pred"), [(["a"], ["a", "b"]), ([], [])])
    def test_rejects_invalid(self, true, pred):
        with pytest.raises(ValueError):
            cohen_kappa(true, pred, ["a", "b"])


class TestGoldClass:
    def test_uses_human_labels(self):
        assert gold_class(_row("1", "POS", "joy")) is NpsClass.PROMOTER
        assert gold_class(_row("2", "NEU", "anger")) is NpsClass.DETRACTOR
        assert gold_class(_row("3", "NEU", "others")) is NpsClass.PASSIVE


class TestEvaluateProxy:
    def test_threshold_changes_agreement(self):
        rows = [
            _row("1", "POS", "joy", "bueno"),
            _row("2", "NEG", "anger", "malo"),
            _row("3", "NEU", "others", "neutro"),
        ]
        analyzer = _FixedAnalyzer(
            {
                "bueno": ("POS", 0.65, "joy"),
                "malo": ("NEG", 0.9, "anger"),
                "neutro": ("NEU", 0.6, "others"),
            }
        )
        result = evaluate_proxy(rows, analyzer, promoter_min=0.60, thresholds=(0.60, 0.70))
        assert result.selected.accuracy == 1.0
        assert result.selected.kappa == 1.0
        assert result.selected.index_bias == 0
        low, high = result.sweep
        assert low.kappa == 1.0
        assert high.accuracy == pytest.approx(2 / 3)
        assert high.predicted_index == -33
        assert result.confusion["promoter"]["promoter"] == 1

    def test_rejects_empty(self):
        with pytest.raises(ValueError):
            evaluate_proxy([], DemoAnalyzer())

    def test_demo_reference_on_project_sample(self):
        result = evaluate_proxy(load_eval_rows(DATASET), DemoAnalyzer())
        assert result.n == 60
        assert result.selected.kappa >= 0.60
        by_threshold = {p.promoter_min: p for p in result.sweep}
        assert by_threshold[0.60].kappa > by_threshold[0.70].kappa
        assert set(result.to_dict()["confusion"]) == set(NPS_LABELS)


class TestEvidenceIsCurrent:
    def test_committed_metrics_match_a_fresh_run(self):
        stored = json.loads(
            (ROOT / "docs" / "experiments" / "nps-proxy" / "metrics.json").read_text(
                encoding="utf-8"
            )
        )
        fresh = evaluate_proxy(load_eval_rows(DATASET), DemoAnalyzer()).to_dict()
        assert stored == json.loads(json.dumps(fresh))
