"""Rendimiento del Radar con historial grande sin cambiar su semántica (issue #9)."""

from __future__ import annotations

import importlib.util
import json
import math
import random
from fractions import Fraction
from pathlib import Path

import pytest

from emoscope.insights import relationship
from emoscope.insights.relationship import build_report, fisher_greater
from emoscope.repository import AnalysisRepository

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark():
    spec = importlib.util.spec_from_file_location(
        "benchmark_radar", ROOT / "scripts" / "benchmark_radar.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exact_fisher(focus_hits, focus_total, other_hits, other_total):
    """Referencia exacta con enteros (la implementación anterior)."""
    population = focus_total + other_total
    successes = focus_hits + other_hits
    if population == 0:
        return 1.0
    numerator = sum(
        math.comb(successes, x) * math.comb(population - successes, focus_total - x)
        for x in range(focus_hits, min(successes, focus_total) + 1)
    )
    return float(min(Fraction(1), Fraction(numerator, math.comb(population, focus_total))))


class TestFisherLogScale:
    @pytest.mark.parametrize("seed", range(5))
    def test_matches_exact_reference(self, seed):
        # Arrange
        rng = random.Random(seed)
        for _ in range(200):
            focus_total = rng.randint(0, 400)
            other_total = rng.randint(0, 400)
            focus_hits = rng.randint(0, focus_total)
            other_hits = rng.randint(0, other_total)
            args = (focus_hits, focus_total, other_hits, other_total)
            # Act / Assert
            assert fisher_greater(*args) == pytest.approx(
                _exact_fisher(*args), rel=1e-9, abs=1e-300
            )

    @pytest.mark.parametrize(
        "args",
        [
            (0, 1000, 2000, 4000),
            (190, 1000, 810, 4000),
            (230, 1000, 770, 4000),
            (999, 1000, 1, 4000),
        ],
    )
    def test_large_tables_match_exact_reference(self, args):
        assert fisher_greater(*args) == pytest.approx(_exact_fisher(*args), rel=1e-9, abs=1e-300)

    def test_large_counts_are_finite(self):
        p = fisher_greater(900, 2500, 300, 2500)
        assert 0.0 <= p < 1e-50
        assert fisher_greater(0, 2500, 0, 2500) == 1.0


@pytest.fixture(scope="module")
def history(tmp_path_factory):
    path = tmp_path_factory.mktemp("radar") / "large.sqlite3"
    _load_benchmark().seed_database(path, 3000, seed=11)
    with AnalysisRepository(path) as repository:
        return list(repository.iter_all())


class TestLargeHistory:
    def test_report_is_identical_to_exact_fisher(self, history, monkeypatch):
        # Arrange
        fast = build_report(history)
        monkeypatch.setattr(relationship, "fisher_greater", _exact_fisher)
        # Act
        exact = build_report(history)
        # Assert
        assert fast.total == exact.total == 3000
        assert fast.index == exact.index
        assert [s.count for s in fast.segments] == [s.count for s in exact.segments]
        assert fast.pain_drivers and fast.loyalty_drivers  # Fisher sí trabaja
        assert fast.pain_drivers == exact.pain_drivers
        assert fast.loyalty_drivers == exact.loyalty_drivers
        assert fast.trend == exact.trend
        assert fast.readings == exact.readings

    def test_page_renders_with_large_history(self, settings, analyzer, tmp_path):
        from fastapi.testclient import TestClient

        from emoscope.api import create_app

        path = tmp_path / "page.sqlite3"
        _load_benchmark().seed_database(path, 2000, seed=3)
        repository = AnalysisRepository(path)
        app = create_app(
            settings=settings.model_copy(update={"database_path": str(path)}),
            analyzer=analyzer,
            repository=repository,
        )
        with TestClient(app) as client:
            for period in ("todo", "30", "7"):
                response = client.get(f"/relacionamiento?periodo={period}")
                assert response.status_code == 200
                assert "Proxy de recomendación" in response.text
        repository.close()


class TestBenchmarkScript:
    def test_writes_reproducible_evidence(self, tmp_path):
        # Arrange
        script = _load_benchmark()
        baseline = tmp_path / "antes.json"
        baseline.write_text(
            json.dumps({"results": [{"n": 40, "page_all_ms": 1.0, "page_30d_ms": 1.0}]}),
            encoding="utf-8",
        )
        # Act
        code = script.main(
            [
                "--sizes",
                "40",
                "--repeats",
                "1",
                "--output-dir",
                str(tmp_path),
                "--baseline",
                str(baseline),
            ]
        )
        # Assert
        assert code == 0
        data = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))
        assert data["results"][0]["n"] == 40
        assert {"page_all_ms", "load_ms", "build_report_ms"} <= set(data["results"][0])
        report = (tmp_path / "README.md").read_text(encoding="utf-8")
        assert "Todo (antes)" in report and "Reproducir" in report

    def test_seed_is_deterministic(self, tmp_path):
        script = _load_benchmark()
        texts = []
        for name in ("a.sqlite3", "b.sqlite3"):
            script.seed_database(tmp_path / name, 30, seed=5)
            with AnalysisRepository(tmp_path / name) as repository:
                texts.append(sorted(s.analysis.text for s in repository.iter_all()))
        assert texts[0] == texts[1]
