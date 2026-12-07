from __future__ import annotations

import pytest


class TestPublicPages:
    def test_index(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "Convierte comentarios en prioridades" in response.text
        assert 'name="viewport"' in response.text
        assert 'lang="es"' in response.text

    def test_index_has_form(self, client):
        response = client.get("/")
        assert 'name="text"' in response.text
        assert 'action="/analyze"' in response.text
        assert 'id="file"' in response.text

    def test_static_css(self, client):
        response = client.get("/static/app.css")
        assert response.status_code == 200
        assert "text/css" in response.headers["content-type"]
        assert "@media (min-width" in response.text

    def test_not_found(self, client):
        assert client.get("/no-existe").status_code == 404


class TestHealth:
    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["model_mode"] == "demo"
        assert data["commercial_use"] is False
        assert "pysentimiento/robertuito-emotion-analysis" in data["models"]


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

    def test_batch_api_invalid(self, client):
        response = client.post(
            "/api/batch",
            files={"file": ("comments.csv", b"id,text\n", "text/csv")},
        )
        assert response.status_code == 400

    def test_batch_api_requires_file(self, client):
        assert client.post("/api/batch").status_code == 422
