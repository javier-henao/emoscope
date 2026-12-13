from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from emoscope.api import create_app
from emoscope.api.ui.relationship import PeriodWindow, _gauge, _trend_chart, money
from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.insights.relationship import TrendPoint
from emoscope.repository import AnalysisRepository

ROOT = Path(__file__).resolve().parents[1]


def _save(repository, analysis_id, text, sentiment, emotion, *, urgent=False):
    repository.save(
        Analysis(
            id=analysis_id,
            text=text,
            sentiment=sentiment,
            sentiment_score=0.9,
            emotion=emotion,
            emotion_score=0.9,
            urgent=urgent,
            model_version="test",
        )
    )


@pytest.fixture
def populated(repository):
    _save(repository, "p1", "Excelente atención del equipo", Sentiment.POS, Emotion.JOY)
    _save(repository, "p2", "Excelente producto", Sentiment.POS, Emotion.OTHERS)
    _save(repository, "d1", "El envío llegó roto", Sentiment.NEG, Emotion.ANGER, urgent=True)
    _save(repository, "n1", "La factura llegó", Sentiment.NEU, Emotion.OTHERS)
    return repository


class TestRelationshipPage:
    def test_empty_state(self, client):
        response = client.get("/relacionamiento")
        assert response.status_code == 200
        assert "Radar de Relación" in response.text
        assert "El radar se enciende" in response.text
        assert 'aria-current="page"' in response.text

    def test_renders_report(self, client, populated):
        response = client.get("/relacionamiento")
        assert response.status_code == 200
        body = response.text
        assert "Proxy de recomendación" in body
        assert "No es un NPS oficial" in body
        assert "+25" in body
        for name in ("Críticos", "En riesgo", "Satisfechos silenciosos", "Embajadores"):
            assert name in body
        assert "Lo que duele" in body
        assert "Se necesitan al menos 10 detractores" in body
        assert "intervalo referencial" in body
        assert "Supuestos ilustrativos" in body
        assert "/static/relationship.css" in body
        assert "/static/relationship.js" in body

    def test_value_at_risk_uses_query_assumptions(self, client, populated):
        response = client.get("/relacionamiento?valor=2000000&fuga=50&alcance=3")
        assert "$ 3.000.000" in response.text
        assert "fuera de rango" not in response.text

    def test_invalid_assumptions_fall_back(self, client, populated):
        response = client.get("/relacionamiento?valor=abc&fuga=500&alcance=0")
        assert response.status_code == 200
        assert "fuera de rango" in response.text
        assert (
            'name="fuga" min="0" max="100" step="1" inputmode="numeric" value="100"'
            in response.text
        )

    def test_is_read_only(self, client, populated, repository):
        before = repository.stats().to_dict()
        changes_before = repository._connection.total_changes
        client.get("/relacionamiento")
        assert repository.stats().to_dict() == before
        assert repository._connection.total_changes == changes_before

    def test_large_history_renders(self, client, repository):
        for index in range(300):
            sentiment = Sentiment.NEG if index % 3 == 0 else Sentiment.POS
            _save(
                repository,
                f"bulk-{index}",
                f"Comentario sintético {index} sobre el servicio",
                sentiment,
                Emotion.ANGER if sentiment is Sentiment.NEG else Emotion.JOY,
            )

        response = client.get("/relacionamiento?periodo=todo")

        assert response.status_code == 200
        assert "Radar de Relación" in response.text
        assert "300" in response.text

    def test_has_security_headers(self, client):
        response = client.get("/relacionamiento")
        assert "Content-Security-Policy" in response.headers
        assert response.headers["Cache-Control"] == "no-store"

    def test_navigation_links_to_radar(self, client):
        assert 'href="/relacionamiento"' in client.get("/").text

    def test_static_assets_exist(self, client):
        assert client.get("/static/relationship.css").status_code == 200
        assert client.get("/static/relationship.js").status_code == 200

    def test_survey_matrix_accessibility_safeguards(self):
        text = (ROOT / "templates" / "relationship.html").read_text(encoding="utf-8")
        assert 'class="table-wrap"' in text
        assert '<th scope="col">' in text
        assert '<th scope="row">' in text
        assert '<span class="visually-hidden">{{ state }}: </span>' in text

    def test_relationship_css_contrast_and_focus_tokens(self):
        text = (ROOT / "static" / "relationship.css").read_text(encoding="utf-8")
        assert "--rr-gold-text" in text
        assert "--rr-passive: light-dark(#6f6253, #b7a894)" in text
        assert ", 35%)" in text
        assert ".rr-spike :focus-visible" in text


class TestPresentationHelpers:
    def test_money_uses_dot_thousands(self):
        assert money(1234567.4) == "$ 1.234.567"
        assert money(0) == "$ 0"

    @pytest.mark.parametrize(
        ("index", "fill"), [(-100, 0.0), (0, 50.0), (100, 100.0), (500, 100.0)]
    )
    def test_gauge_fill(self, index, fill):
        assert _gauge(index)["fill"] == fill

    def test_gauge_dot_is_on_top_at_zero(self):
        geometry = _gauge(0)
        assert geometry["x"] == 100.0
        assert geometry["y"] == 20.0

    def test_trend_chart_empty_and_single(self):
        assert _trend_chart([])["points"] == []
        from datetime import date

        single = _trend_chart([TrendPoint(date(2026, 12, 1), 2, 1, 0)])
        assert len(single["points"]) == 1
        assert single["path"].startswith("M")

    def test_template_has_no_inline_script(self):
        text = (ROOT / "templates" / "relationship.html").read_text(encoding="utf-8")
        assert "<script>" not in text


def _csrf(html: str) -> str:
    import re

    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match
    return match.group(1)


DEMO_SURVEY = ROOT / "static" / "ejemplos" / "encuesta_nps_demo.csv"
SMALL_SURVEY = (
    "id,text,nps\n"
    "NPS-1,Excelente atención del asesor,10\n"
    "NPS-2,Estoy harto de llamar y la queja sigue abierta,9\n"
    "NPS-3,Pésimo servicio y nadie atiende,2\n"
).encode()


class TestSurveyUpload:
    def test_upload_demo_survey(self, client, repository):
        token = _csrf(client.get("/relacionamiento").text)
        response = client.post(
            "/relacionamiento/encuesta",
            data={"csrf_token": token},
            files={"file": ("encuesta.csv", SMALL_SURVEY, "text/csv")},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"].startswith("/relacionamiento?encuesta=")
        page = client.get(response.headers["location"]).text
        assert "Encuesta cargada" in page
        assert "Encuesta NPS (nota real)" in page
        assert "Riesgo oculto" in page
        assert "Estoy harto de llamar" in page  # nota 9 con texto de enojo
        assert "IC 95 %" in page
        assert "kappa" in page
        assert repository.stats().total >= 1

    def test_survey_scores_work_with_memory_database(self, settings, analyzer):
        repository = AnalysisRepository(":memory:")
        app = create_app(
            settings=settings.model_copy(update={"database_path": ":memory:"}),
            analyzer=analyzer,
            repository=repository,
        )
        try:
            with TestClient(app) as memory_client:
                token = _csrf(memory_client.get("/relacionamiento").text)
                response = memory_client.post(
                    "/relacionamiento/encuesta",
                    data={"csrf_token": token},
                    files={"file": ("encuesta.csv", SMALL_SURVEY, "text/csv")},
                    follow_redirects=False,
                )
                page = memory_client.get(response.headers["location"]).text
            assert response.status_code == 303
            assert "Encuesta NPS (nota real)" in page
        finally:
            repository.close()

    def test_survey_does_not_overwrite_analysis_with_same_id(self, client, repository):
        _save(
            repository,
            "1",
            "Comentario original del historial",
            Sentiment.NEG,
            Emotion.ANGER,
        )
        token = _csrf(client.get("/relacionamiento").text)
        response = client.post(
            "/relacionamiento/encuesta",
            data={"csrf_token": token},
            files={
                "file": (
                    "encuesta.csv",
                    b"id,text,nps\n1,Comentario de la encuesta,9\n",
                    "text/csv",
                )
            },
            follow_redirects=False,
        )

        assert response.status_code == 303
        original = repository.get("1")
        assert original is not None
        assert original.text == "Comentario original del historial"
        scores = repository.all_nps_scores()
        assert len(scores) == 1
        assert next(iter(scores)).startswith("nps-")
        assert repository.stats().total == 2

    def test_upload_requires_csrf(self, client):
        client.get("/relacionamiento")
        response = client.post(
            "/relacionamiento/encuesta",
            data={"csrf_token": "falso"},
            files={"file": ("e.csv", b"id,text,nps\n1,Excelente servicio,9\n", "text/csv")},
        )
        assert response.status_code == 403
        assert "expiró" in response.text

    def test_upload_invalid_csv_shows_error(self, client):
        token = _csrf(client.get("/relacionamiento").text)
        response = client.post(
            "/relacionamiento/encuesta",
            data={"csrf_token": token},
            files={"file": ("e.csv", b"id,text\n1,Excelente servicio\n", "text/csv")},
        )
        assert response.status_code == 400
        assert "id, text y nps" in response.text

    def test_upload_rejects_cross_origin(self, client):
        response = client.post(
            "/relacionamiento/encuesta",
            headers={"Origin": "https://evil.example"},
            files={"file": ("e.csv", b"id,text,nps\n1,Hola,9\n", "text/csv")},
        )
        assert response.status_code == 403

    def test_demo_csv_is_served(self, client):
        response = client.get("/static/ejemplos/encuesta_nps_demo.csv")
        assert response.status_code == 200
        assert response.text.startswith("id,text,nps")


class TestPeriodAndSpike:
    def test_period_chips_and_comparison(self, client, populated):
        body = client.get("/relacionamiento?periodo=7").text
        assert 'aria-label="Periodo del análisis"' in body
        assert 'href="/relacionamiento?periodo=30"' in body
        assert "días anteriores" in body
        assert 'name="periodo" value="7"' in body

    def test_unknown_period_falls_back_to_all(self, client, populated):
        body = client.get("/relacionamiento?periodo=999").text
        assert 'href="/relacionamiento?periodo=todo" class="is-active"' in body

    def test_spike_banner(self, client, repository):
        import sqlite3

        for i in range(4):
            _save(repository, f"b{i}", "Excelente servicio", Sentiment.POS, Emotion.JOY)
        for i in range(3):
            _save(repository, f"s{i}", "Pésimo servicio", Sentiment.NEG, Emotion.ANGER)
        conn = sqlite3.connect(repository.path)
        try:
            conn.execute(
                "UPDATE analyses SET created_at = ? WHERE id LIKE 'b%'",
                ("2026-01-01T15:00:00+00:00",),
            )
            conn.commit()
        finally:
            conn.close()
        body = client.get("/relacionamiento").text
        assert "Alerta de pico" in body
        assert "/email?kind=report" in body


class TestPeriodSignificance:
    def _window(self, current, previous, margin):
        return PeriodWindow(
            key="30",
            label="30 días",
            days=30,
            previous_index=previous,
            previous_total=100,
            current_index=current,
            current_margin=margin,
            previous_margin=margin,
        )

    def test_change_beyond_combined_margin_is_significant(self):
        # margen combinado = sqrt(10² + 10²) = 14,1 pts
        assert self._window(20, 0, 10.0).significant
        assert not self._window(10, 0, 10.0).significant

    def test_without_previous_period_is_not_significant(self):
        window = PeriodWindow("7", "7 días", 7, None, 0, current_index=30)
        assert window.delta is None
        assert not window.significant
