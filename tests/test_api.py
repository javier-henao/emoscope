from __future__ import annotations

import codecs
import csv
import json
import re
from io import StringIO
from pathlib import Path

import pytest

from emoscope.api.ui.router import mlflow_run_url
from emoscope.domain import Analysis, Emotion, Sentiment
from emoscope.history_export import EXPORT_COLUMNS

ROOT = Path(__file__).resolve().parents[1]


def _csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def _csv_rows(content: bytes) -> list[list[str]]:
    return list(csv.reader(StringIO(content.decode("utf-8-sig"))))


class TestPublicPages:
    def test_index(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "Qué revisar primero" in response.text
        assert 'name="viewport"' in response.text
        assert 'lang="es"' in response.text

    def test_index_queue_uses_masked_history(self, client):
        client.post(
            "/api/analyze",
            json={"text": "Soy Ana, cédula 1.234.567.890, pésimo servicio"},
        )

        response = client.get("/")

        assert "queue__item" in response.text
        assert "Soy [NOMBRE]" in response.text
        assert "1.234.567.890" not in response.text
        assert "Urgente" in response.text

    def test_index_queue_puts_urgent_first(self, client):
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        client.post("/api/analyze", json={"text": "Excelente servicio, gracias"})

        response = client.get("/")

        assert response.text.index("Pésimo servicio") < response.text.index("Excelente servicio")

    def test_analyze_page_has_all_forms(self, client):
        response = client.get("/analizar")
        assert 'name="text"' in response.text
        assert 'action="/analyze"' in response.text
        assert 'id="file"' in response.text
        assert 'action="/paste"' in response.text

    def test_static_css(self, client):
        response = client.get("/static/app.css")
        assert response.status_code == 200
        assert "text/css" in response.headers["content-type"]
        assert "@media (min-width" in response.text

    def test_not_found(self, client):
        assert client.get("/no-existe").status_code == 404


class TestPageSeparation:
    @staticmethod
    def _seed(repository, count: int = 13):
        for index in range(count):
            repository.save(
                Analysis(
                    id=f"item-{index:02d}",
                    text=f"Comentario sintético {index}",
                    sentiment=Sentiment.NEG if index % 2 else Sentiment.POS,
                    sentiment_score=0.9,
                    emotion=Emotion.ANGER if index % 2 else Emotion.JOY,
                    emotion_score=0.9,
                    urgent=index % 3 == 0,
                    urgency_reason="Motivo sintético.",
                )
            )

    def test_analyze_redirects_to_detail(self, client):
        response = client.post(
            "/analyze",
            data={"text": "Excelente atención, gracias"},
            follow_redirects=False,
        )

        assert response.status_code == 303
        assert response.headers["location"].startswith("/analisis/")

    def test_batch_redirects_to_paginated_history(self, client, sample_csv):
        response = client.post(
            "/batch",
            files={"file": ("comments.csv", sample_csv, "text/csv")},
            follow_redirects=False,
        )

        assert response.status_code == 303
        assert response.headers["location"].startswith("/historial?history=batch")

    def test_history_paginates_twelve_items(self, client, repository):
        self._seed(repository, 13)

        first = client.get("/historial")
        second = client.get("/historial?page=2")

        assert first.text.count('<li class="queue__item') == 12
        assert second.text.count('<li class="queue__item') == 1
        assert "<strong>1\u201312</strong>" in first.text
        assert "<strong>13\u201313</strong>" in second.text
        assert "Siguiente" in first.text

    def test_history_clamps_out_of_range_page(self, client, repository):
        self._seed(repository, 13)

        response = client.get("/historial?page=99")

        assert response.status_code == 200
        assert "<strong>13\u201313</strong>" in response.text

    def test_history_filter_and_counts(self, client, repository):
        self._seed(repository, 13)

        response = client.get("/historial?filtro=urgentes")
        counts = repository.filter_counts()

        assert "<strong>1\u20135</strong>" in response.text
        assert counts["urgentes"] == 5

    def test_detail_page_shows_full_analysis(self, client, repository):
        self._seed(repository, 1)

        response = client.get("/analisis/item-00")

        assert response.status_code == 200
        assert "Detalle del análisis" in response.text
        assert "Comentario sintético 0" in response.text
        assert "Marcar revisado" in response.text

    def test_detail_missing_returns_404_page(self, client):
        response = client.get("/analisis/no-existe")

        assert response.status_code == 404
        assert "No encontramos esa página" in response.text

    def test_experiments_page_renders_evidence(self, client, monkeypatch):
        monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5050")
        response = client.get("/experimentos")

        assert response.status_code == 200
        assert "Experimentos MLflow" in response.text
        assert "sensible-055" in response.text
        assert 'href="http://127.0.0.1:5050"' in response.text
        assert 'target="_blank"' in response.text
        assert 'rel="noopener noreferrer"' in response.text
        candidate = json.loads(
            (ROOT / "docs" / "experiments" / "candidate.json").read_text(encoding="utf-8")
        )
        expected = (
            "http://127.0.0.1:5050/#/experiments/"
            f"{candidate['experiment_id']}/runs/{candidate['run_id']}"
        )
        assert f'href="{expected}"' in response.text

    def test_experiments_page_rejects_invalid_mlflow_url(self, client, monkeypatch):
        monkeypatch.setenv("MLFLOW_TRACKING_URI", "javascript:alert(1)")
        response = client.get("/experimentos")

        assert response.status_code == 200
        assert 'href="javascript:' not in response.text
        assert "Configura" in response.text

    def test_mlflow_run_url_validation(self):
        assert (
            mlflow_run_url("http://127.0.0.1:5050/", "1", "abc")
            == "http://127.0.0.1:5050/#/experiments/1/runs/abc"
        )
        assert mlflow_run_url("javascript:alert(1)", "1", "abc") is None
        assert mlflow_run_url("http://127.0.0.1:5050", "no-numerico", "abc") is None
        assert mlflow_run_url("http://127.0.0.1:5050", "1", None) is None

    def test_model_page_renders_license(self, client):
        response = client.get("/modelo")

        assert response.status_code == 200
        assert "Modelo y licencia" in response.text
        assert "académico" in response.text.lower()


class TestHealth:
    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["model_mode"] == "demo"
        assert data["commercial_use"] is False
        assert "demo-lexicon-0.1" in data["models"]
        assert "pysentimiento/robertuito-emotion-analysis" not in data["models"]


class TestFormAnalysis:
    def test_analyze_form(self, client):
        response = client.post("/analyze", data={"text": "Excelente atención, gracias"})
        assert response.status_code == 200
        assert "Alegría" in response.text
        assert "Positivo" in response.text

    def test_analyze_form_urgent(self, client):
        response = client.post("/analyze", data={"text": "Pésimo servicio, estoy enojado"})
        assert response.status_code == 200
        assert "Enojo" in response.text
        assert "Urgente" in response.text

    def test_analyze_form_empty(self, client):
        response = client.post("/analyze", data={"text": "   "})
        assert response.status_code == 400
        assert "no puede estar vacío" in response.text

    def test_analyze_form_too_long(self, client):
        response = client.post("/analyze", data={"text": "x" * 201})
        assert response.status_code == 400
        assert "máximo" in response.text

    def test_analyze_form_redacts(self, client):
        response = client.post("/analyze", data={"text": "Escribe a ana@example.com"})
        assert response.status_code == 200
        assert "[EMAIL]" in response.text


class TestApiAnalysis:
    def test_api_analyze(self, client):
        response = client.post("/api/analyze", json={"text": "Excelente atención"})
        assert response.status_code == 200
        data = response.json()
        assert data["emotion"] == "joy"
        assert data["sentiment"] == "POS"
        assert data["urgent"] is False

    def test_api_custom_id(self, client):
        response = client.post("/api/analyze", json={"text": "Hola", "id": "api-1"})
        assert response.status_code == 200
        assert response.json()["id"] == "api-1"

    def test_api_redacts_name_address_and_id(self, client):
        text = (
            "Soy Carlos Pérez, vivo en la Calle 10 # 5-20, mi cédula es "
            "1.234.567.890 y mi celular 300 123 4567. Pésimo servicio."
        )

        response = client.post("/api/v1/predict", json={"text": text})

        assert response.status_code == 200
        assert response.json()["text"] == (
            "Soy [NOMBRE], vivo en la [DIRECCIÓN], mi cédula es [ID] "
            "y mi celular [TELÉFONO]. Pésimo servicio."
        )

    def test_api_empty_text(self, client):
        response = client.post("/api/analyze", json={"text": ""})
        assert response.status_code == 422

    def test_api_long_text(self, client):
        response = client.post("/api/analyze", json={"text": "x" * 2001})
        assert response.status_code == 422

    def test_api_whitespace_text(self, client):
        response = client.post("/api/analyze", json={"text": "   "})
        assert response.status_code == 400

    def test_api_analyses(self, client):
        client.post("/api/analyze", json={"text": "Uno"})
        response = client.get("/api/analyses?limit=1")
        assert response.status_code == 200
        assert len(response.json()) == 1

    @pytest.mark.parametrize("limit", [0, 101])
    def test_api_analyses_invalid_limit(self, client, limit):
        assert client.get(f"/api/analyses?limit={limit}").status_code == 422

    def test_api_stats(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})
        response = client.get("/api/stats")
        assert response.status_code == 200
        assert response.json()["total"] == 1


class TestClearHistory:
    def test_index_links_to_confirmations_next_to_history(self, client, repository):
        client.post("/api/analyze", json={"id": "reviewed", "text": "Excelente"})
        client.post("/api/analyze", json={"id": "pending", "text": "Pésimo servicio"})
        repository.set_reviewed("reviewed", True)

        response = client.get("/historial")

        assert 'href="/history/clear/confirm?scope=all"' in response.text
        assert 'href="/history/clear/confirm?scope=reviewed"' in response.text
        assert "Borrar todo (2)" in response.text
        assert "Borrar revisados (1)" in response.text
        assert "El borrado exige confirmación" in response.text

    def test_confirmation_page_does_not_delete(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})

        response = client.get("/history/clear/confirm")

        assert response.status_code == 200
        assert 'method="post"' in response.text
        assert 'action="/history/clear"' in response.text
        assert 'name="csrf_token"' in response.text
        assert 'name="scope" value="all"' in response.text
        assert "Advertencia" in response.text
        assert "exportar todo el historial a CSV" in response.text
        assert "Cancelar" in response.text
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_reviewed_confirmation_counts_only_reviewed(self, client, repository):
        client.post("/api/analyze", json={"id": "reviewed", "text": "Excelente"})
        client.post("/api/analyze", json={"id": "pending", "text": "Pésimo servicio"})
        repository.set_reviewed("reviewed", True)

        response = client.get("/history/clear/confirm?scope=reviewed")

        assert response.status_code == 200
        assert 'name="scope" value="reviewed"' in response.text
        assert "Se eliminarán 1 análisis marcados como revisados" in response.text
        assert "Los pendientes se conservarán" in response.text
        assert "exportar los revisados a CSV" in response.text
        assert "Cancelar" in response.text

    def test_post_without_token_is_forbidden_and_keeps_history(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})

        response = client.post("/history/clear", data={})

        assert response.status_code == 403
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_post_with_wrong_token_is_forbidden(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})
        client.get("/history/clear/confirm")

        response = client.post("/history/clear", data={"csrf_token": "incorrecto"})

        assert response.status_code == 403
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_post_without_cookie_is_forbidden(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})
        confirm = client.get("/history/clear/confirm")
        token = _csrf_token(confirm.text)
        client.cookies.clear()

        response = client.post("/history/clear", data={"csrf_token": token})

        assert response.status_code == 403
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_post_with_valid_token_clears_history(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        confirm = client.get("/history/clear/confirm")

        response = client.post(
            "/history/clear",
            data={"csrf_token": _csrf_token(confirm.text)},
            follow_redirects=False,
        )

        assert response.status_code == 303
        assert response.headers["location"] == "/?history=cleared"
        stats = client.get("/api/v1/stats").json()
        assert stats["total"] == 0
        assert stats["urgent"] == 0
        assert client.get("/api/v1/analyses").json() == []

    def test_post_reviewed_clears_only_reviewed_and_updates_stats(self, client, repository):
        client.post("/api/analyze", json={"id": "reviewed", "text": "Excelente atención"})
        client.post(
            "/api/analyze",
            json={"id": "pending", "text": "Pésimo servicio, estoy enojado"},
        )
        repository.set_reviewed("reviewed", True)
        confirm = client.get("/history/clear/confirm?scope=reviewed")

        response = client.post(
            "/history/clear",
            data={"csrf_token": _csrf_token(confirm.text), "scope": "reviewed"},
            follow_redirects=False,
        )

        assert response.status_code == 303
        assert response.headers["location"] == "/?history=reviewed_cleared"
        stats = client.get("/api/v1/stats").json()
        assert stats["total"] == 1
        assert [item["id"] for item in client.get("/api/v1/analyses").json()] == ["pending"]
        page = client.get("/")
        assert "#pending" in page.text
        assert "#reviewed" not in page.text
        assert "chart__donut" in page.text

    def test_reviewed_message_is_shown_after_redirect(self, client):
        response = client.get("/?history=reviewed_cleared")

        assert "Análisis revisados borrados" in response.text
        assert "Los pendientes se conservan" in response.text

    def test_reviewed_post_with_invalid_csrf_keeps_history(self, client, repository):
        client.post("/api/analyze", json={"id": "reviewed", "text": "Excelente"})
        client.post("/api/analyze", json={"id": "pending", "text": "Pésimo servicio"})
        repository.set_reviewed("reviewed", True)
        client.get("/history/clear/confirm?scope=reviewed")

        response = client.post(
            "/history/clear",
            data={"csrf_token": "incorrecto", "scope": "reviewed"},
        )

        assert response.status_code == 403
        assert client.get("/api/v1/stats").json()["total"] == 2

    def test_post_with_unknown_scope_does_not_delete(self, client):
        client.post("/api/analyze", json={"text": "Excelente"})
        confirm = client.get("/history/clear/confirm")

        response = client.post(
            "/history/clear",
            data={"csrf_token": _csrf_token(confirm.text), "scope": "otro"},
        )

        assert response.status_code == 400
        assert "no es válida" in response.text
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_cleared_message_is_shown_after_redirect(self, client):
        response = client.get("/?history=cleared")

        assert "Historial borrado" in response.text


class TestHistoryCharts:
    def test_charts_show_empty_state_without_history(self, client):
        response = client.get("/")

        assert "Distribución del historial" in response.text
        assert "Aún no hay datos" in response.text
        assert "chart__donut" not in response.text

    def test_charts_render_real_history(self, client):
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        client.post("/api/analyze", json={"text": "Excelente servicio, gracias"})

        response = client.get("/")

        assert "Aún no hay datos" not in response.text
        assert "chart__donut" in response.text
        assert "Urgentes" in response.text
        assert "No urgentes" in response.text
        assert "50.0%" in response.text

    def test_charts_clear_after_history_is_deleted(self, client):
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        confirm = client.get("/history/clear/confirm")

        client.post(
            "/history/clear",
            data={"csrf_token": _csrf_token(confirm.text)},
            follow_redirects=False,
        )
        response = client.get("/")

        assert "Aún no hay datos" in response.text
        assert "chart__donut" not in response.text


class TestReviewHistory:
    def test_index_review_form_has_csrf_token(self, client):
        client.post("/api/analyze", json={"text": "Excelente atención, gracias"})

        response = client.get("/")

        assert 'action="/history/review"' in response.text
        assert 'name="csrf_token"' in response.text
        assert "emoscope_csrf" in response.cookies

    def test_mark_and_undo_reviewed(self, client):
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        analysis_id = client.get("/api/v1/analyses").json()[0]["id"]
        page = client.get("/")
        assert 'data-pending-urgent="1"' in page.text

        response = client.post(
            "/history/review",
            data={
                "analysis_id": analysis_id,
                "reviewed": "1",
                "csrf_token": _csrf_token(page.text),
            },
            follow_redirects=False,
        )

        assert response.status_code == 303
        assert response.headers["location"] == "/?history=reviewed"
        page = client.get("/?history=reviewed")
        assert 'data-pending-urgent="0"' in page.text
        assert "Estado de revisión actualizado." in page.text
        assert 'data-reviewed="true"' in page.text
        assert "Deshacer revisado" in page.text
        assert client.get("/api/v1/stats").json()["urgent"] == 1
        assert "reviewed" not in client.get("/api/v1/analyses").json()[0]

        response = client.post(
            "/history/review",
            data={
                "analysis_id": analysis_id,
                "reviewed": "0",
                "csrf_token": _csrf_token(page.text),
            },
            follow_redirects=False,
        )

        assert response.status_code == 303
        page = client.get("/")
        assert 'data-pending-urgent="1"' in page.text
        assert 'data-reviewed="false"' in page.text
        assert "Marcar revisado" in page.text

    def test_review_without_token_is_forbidden(self, client, repository):
        client.post("/api/analyze", json={"text": "Pésimo servicio, estoy enojado"})
        analysis_id = client.get("/api/v1/analyses").json()[0]["id"]

        response = client.post(
            "/history/review",
            data={"analysis_id": analysis_id, "reviewed": "1"},
        )

        assert response.status_code == 403
        saved = repository.get(analysis_id)
        assert saved is not None
        assert saved.reviewed is False

    def test_pending_urgent_is_listed_first(self, client, repository):
        def stored(analysis_id: str, text: str, *, urgent: bool, reviewed: bool = False):
            return Analysis(
                id=analysis_id,
                text=text,
                sentiment=Sentiment.NEG,
                sentiment_score=0.9,
                emotion=Emotion.ANGER,
                emotion_score=0.8,
                urgent=urgent,
                reviewed=reviewed,
            )

        repository.save(stored("p-normal", "Pendiente normal", urgent=False))
        repository.save(stored("r-urgent", "Revisado urgente", urgent=True, reviewed=True))
        repository.save(stored("p-urgent", "Pendiente urgente", urgent=True))
        repository.save(stored("r-normal", "Revisado normal", urgent=False, reviewed=True))

        page = client.get("/historial?orden=prioridad")

        expected = [
            "Pendiente urgente",
            "Pendiente normal",
            "Revisado urgente",
            "Revisado normal",
        ]
        positions = [page.text.index(text) for text in expected]
        assert positions == sorted(positions)

    def test_review_missing_analysis_returns_404(self, client):
        client.post("/api/analyze", json={"text": "Excelente atención, gracias"})
        token = _csrf_token(client.get("/").text)

        response = client.post(
            "/history/review",
            data={"analysis_id": "no-existe", "reviewed": "1", "csrf_token": token},
        )

        assert response.status_code == 404
        assert "no existe" in response.text


class TestHistoryExport:
    def test_index_shows_export_link_with_data(self, client):
        client.post("/api/analyze", json={"text": "Excelente atención, gracias"})

        response = client.get("/historial")

        assert 'action="/history/export.csv"' in response.text
        assert "Exportar filtro activo" in response.text
        assert "Exportar todo" in response.text
        assert "Aún no hay datos para exportar." not in response.text

    def test_history_announces_no_data_for_export(self, client):
        response = client.get("/historial")

        assert "Aún no hay datos para exportar." in response.text
        assert 'action="/history/export.csv"' not in response.text

    def test_export_csv_is_utf8_bom_with_masked_text(self, client, repository):
        client.post(
            "/api/analyze",
            json={"id": "a-1", "text": "Pésimo servicio, estoy enojado"},
        )
        client.post(
            "/api/analyze",
            json={
                "id": "a-2",
                "text": "Soy Ana, cédula 1.234.567.890, gracias por responder",
            },
        )
        repository.set_reviewed("a-2", True)

        response = client.get("/history/export.csv")

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert re.search(
            r'attachment; filename="emoscope_todos_\d{4}-\d{2}-\d{2}\.csv"',
            response.headers["content-disposition"],
        )
        assert response.headers["cache-control"] == "no-store"
        assert response.content.startswith(codecs.BOM_UTF8)
        decoded = response.content.decode("utf-8-sig")
        assert "Soy [NOMBRE]" in decoded
        assert "[ID]" in decoded
        assert "Ana" not in decoded
        assert "1.234.567.890" not in decoded

        rows = _csv_rows(response.content)
        assert rows[0] == list(EXPORT_COLUMNS)
        by_id = {row[0]: row for row in rows[1:]}
        assert by_id["a-1"][5] == "Sí"
        assert by_id["a-1"][7] == "No"
        assert by_id["a-2"][7] == "Sí"

    def test_export_neutralizes_formula_cells(self, client, repository):
        repository.save(
            Analysis(
                id="=id",
                text="=1+1",
                sentiment=Sentiment.NEU,
                sentiment_score=0.5,
                emotion=Emotion.OTHERS,
                emotion_score=0.5,
                urgent=False,
                urgency_reason="@motivo",
            )
        )

        rows = _csv_rows(client.get("/history/export.csv").content)

        assert rows[1][0] == "'=id"
        assert rows[1][2] == "'=1+1"
        assert rows[1][6] == "'@motivo"

    def test_export_empty_history_returns_header_only(self, client):
        response = client.get("/history/export.csv")

        assert response.status_code == 200
        assert _csv_rows(response.content) == [list(EXPORT_COLUMNS)]

    @staticmethod
    def _seed_filters(repository):
        def stored(analysis_id, *, sentiment, urgent, text):
            repository.save(
                Analysis(
                    id=analysis_id,
                    text=text,
                    sentiment=sentiment,
                    sentiment_score=0.9,
                    emotion=Emotion.ANGER if sentiment is Sentiment.NEG else Emotion.JOY,
                    emotion_score=0.9,
                    urgent=urgent,
                    urgency_reason="Motivo de prueba.",
                )
            )

        stored("neg-urgent", sentiment=Sentiment.NEG, urgent=True, text="Pésimo servicio")
        stored("pos-reviewed", sentiment=Sentiment.POS, urgent=False, text="Excelente servicio")
        stored("neu-pending", sentiment=Sentiment.NEU, urgent=False, text="Servicio normal")
        repository.set_reviewed("pos-reviewed", True)

    def test_export_uses_active_filter(self, client, repository):
        self._seed_filters(repository)
        expected = {
            "todos": {"neg-urgent", "pos-reviewed", "neu-pending"},
            "pendientes": {"neg-urgent", "neu-pending"},
            "revisados": {"pos-reviewed"},
            "urgentes": {"neg-urgent"},
            "negativos": {"neg-urgent"},
        }

        for export_filter, ids in expected.items():
            response = client.get(
                "/history/export.csv",
                params={"scope": "filter", "queue-filter": export_filter},
            )

            assert {row[0] for row in _csv_rows(response.content)[1:]} == ids

    def test_export_all_ignores_active_filter(self, client, repository):
        self._seed_filters(repository)

        response = client.get(
            "/history/export.csv",
            params={"scope": "all", "queue-filter": "urgentes"},
        )

        assert {row[0] for row in _csv_rows(response.content)[1:]} == {
            "neg-urgent",
            "pos-reviewed",
            "neu-pending",
        }
        assert re.search(
            r'attachment; filename="emoscope_todos_\d{4}-\d{2}-\d{2}\.csv"',
            response.headers["content-disposition"],
        )

    def test_export_unknown_filter_falls_back_to_all(self, client, repository):
        self._seed_filters(repository)

        response = client.get(
            "/history/export.csv",
            params={"scope": "filter", "queue-filter": "desconocido"},
        )

        assert {row[0] for row in _csv_rows(response.content)[1:]} == {
            "neg-urgent",
            "pos-reviewed",
            "neu-pending",
        }

    def test_export_custom_filename_is_sanitized(self, client, repository):
        self._seed_filters(repository)

        response = client.get(
            "/history/export.csv",
            params={"filename": '../../mi "informe"\n.csv'},
        )

        disposition = response.headers["content-disposition"]
        assert 'filename="mi informe.csv"' in disposition
        assert "filename*=UTF-8''mi%20informe.csv" in disposition
        assert ".." not in disposition
        assert "\n" not in disposition
        assert '"mi "informe"' not in disposition

    def test_export_empty_filename_uses_filter_default(self, client, repository):
        self._seed_filters(repository)

        response = client.get(
            "/history/export.csv",
            params={"scope": "filter", "queue-filter": "revisados", "filename": ""},
        )

        assert re.search(
            r'attachment; filename="emoscope_revisados_\d{4}-\d{2}-\d{2}\.csv"',
            response.headers["content-disposition"],
        )

    def test_export_reserved_and_invalid_filename_uses_safe_default(self, client, repository):
        self._seed_filters(repository)

        response = client.get("/history/export.csv", params={"filename": "CON"})

        disposition = response.headers["content-disposition"]
        assert 'filename="_CON.csv"' in disposition
        assert "filename*=UTF-8''_CON.csv" in disposition

    def test_export_accented_filename_has_utf8_variant(self, client, repository):
        self._seed_filters(repository)

        response = client.get("/history/export.csv", params={"filename": "informe_año.csv"})

        disposition = response.headers["content-disposition"]
        assert 'filename="informe_ano.csv"' in disposition
        assert "filename*=UTF-8''informe_a%C3%B1o.csv" in disposition


class TestBatchApi:
    def test_batch_form(self, client, sample_csv):
        response = client.post(
            "/batch",
            files={"file": ("comments.csv", sample_csv, "text/csv")},
        )
        assert response.status_code == 200
        assert "Lote procesado" in response.text
        assert "a-1" not in response.text

    def test_batch_form_invalid(self, client):
        response = client.post(
            "/batch",
            files={"file": ("comments.csv", b"id,text\n", "text/csv")},
        )
        assert response.status_code == 400

    def test_batch_api(self, client, sample_csv):
        response = client.post(
            "/api/batch",
            files={"file": ("comments.csv", sample_csv, "text/csv")},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["id"] == "1"

    def test_batch_api_redacts_pii(self, client):
        csv = ("id,text\n1,Soy Ana vivo en Carrera 45 No. 12-34 cédula 1.234.567.890\n").encode()

        response = client.post(
            "/api/v1/predict/batch",
            files={"file": ("comments.csv", csv, "text/csv")},
        )

        assert response.status_code == 200
        assert response.json()[0]["text"] == ("Soy [NOMBRE] vivo en [DIRECCIÓN] cédula [ID]")

    def test_batch_api_invalid(self, client):
        response = client.post(
            "/api/batch",
            files={"file": ("comments.csv", b"id,text\n", "text/csv")},
        )
        assert response.status_code == 400

    def test_batch_api_requires_file(self, client):
        assert client.post("/api/batch").status_code == 422


class TestPasteApi:
    def test_paste_form_processes_lines_and_ignores_blanks(self, client):
        comments = (
            "Excelente atención, gracias por responder.\n"
            "\n"
            "   \n"
            "Pésimo servicio, estoy enojado.\n"
            "El producto llegó tarde, pero el soporte ayudó."
        )

        response = client.post("/paste", data={"comments": comments})

        assert response.status_code == 200
        assert "Lote procesado" in response.text
        analyses = client.get("/api/v1/analyses").json()
        assert len(analyses) == 3
        assert len({item["id"] for item in analyses}) == 3
        assert client.get("/api/v1/stats").json()["total"] == 3

    def test_paste_form_masks_pii(self, client):
        comments = (
            "Soy Ana, vivo en Carrera 45 No. 12-34, cédula 1.234.567.890.\n"
            "Excelente atención, gracias."
        )

        response = client.post("/paste", data={"comments": comments})

        assert response.status_code == 200
        texts = [item["text"] for item in client.get("/api/v1/analyses").json()]
        assert any(
            "[NOMBRE]" in text and "[DIRECCIÓN]" in text and "[ID]" in text for text in texts
        )

    def test_paste_form_empty_is_rejected(self, client):
        response = client.post("/paste", data={"comments": "\n  \n"})

        assert response.status_code == 400
        assert "No hay comentarios para analizar" in response.text
        assert client.get("/api/v1/stats").json()["total"] == 0

    def test_paste_form_rejects_too_many_lines(self, client):
        comments = "\n".join(f"Comentario número {index}" for index in range(1, 7))

        response = client.post("/paste", data={"comments": comments})

        assert response.status_code == 400
        assert "máximo" in response.text
        assert client.get("/api/v1/stats").json()["total"] == 0

    def test_paste_form_rejects_foreign_text_without_saving(self, client):
        comments = "Excelente atención, gracias.\nGood morning I would like a refund please."

        response = client.post("/paste", data={"comments": comments})

        assert response.status_code == 400
        assert "Solo se aceptan comentarios en español." in response.text
        assert client.get("/api/v1/stats").json()["total"] == 0


class TestLanguageValidation:
    def test_predict_v1_rejects_clear_foreign_text(self, client):
        response = client.post(
            "/api/v1/predict",
            json={"text": "Good morning, I would like a refund please."},
        )

        assert response.status_code == 422
        assert response.json() == {
            "detail": "Solo se aceptan comentarios en español.",
            "code": "invalid_input",
        }

    def test_rejected_text_is_not_in_history_or_stats(self, client):
        client.post(
            "/api/v1/predict",
            json={"text": "Bonjour, je voudrais un remboursement s'il vous plaît."},
        )

        assert client.get("/api/v1/stats").json()["total"] == 0
        assert client.get("/api/v1/analyses").json() == []

    def test_legacy_predict_keeps_400(self, client):
        response = client.post(
            "/api/analyze",
            json={"text": "O atendimento foi péssimo e ninguém respondeu."},
        )

        assert response.status_code == 400
        assert response.json()["code"] == "invalid_input"

    def test_web_form_rejects_foreign_text(self, client):
        response = client.post("/analyze", data={"text": "Buongiorno, vorrei un rimborso."})

        assert response.status_code == 400
        assert "Solo se aceptan comentarios en español." in response.text

    def test_batch_reports_rejected_rows(self, client):
        csv = (
            "id,text\n"
            "1,Excelente atención\n"
            "2,Good morning I would like a refund please.\n"
            "3,Pésimo el wifi\n"
        ).encode()

        response = client.post(
            "/api/v1/predict/batch",
            files={"file": ("comments.csv", csv, "text/csv")},
        )

        assert response.status_code == 422
        detail = response.json()["detail"]
        assert detail.startswith("Solo se aceptan comentarios en español.")
        assert "2" in detail
        assert client.get("/api/v1/stats").json()["total"] == 0
