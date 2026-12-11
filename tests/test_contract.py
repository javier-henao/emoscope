"""Pruebas del contrato HTTP v1, errores y ciclo de vida del modelo."""

from __future__ import annotations

from fastapi.testclient import TestClient

from emoscope.api import create_app
from emoscope.config import Settings
from emoscope.domain import Emotion, Sentiment
from emoscope.inference import AnalyzerUnavailable, DemoAnalyzer, RawPrediction, TextAnalyzer
from emoscope.repository import AnalysisRepository


class CountingAnalyzer:
    """Envuelve el demo y cuenta cuántas veces se carga."""

    model_version = "counting-0.1"

    def __init__(self) -> None:
        self.load_count = 0
        self._inner = DemoAnalyzer()

    def load(self) -> None:
        self.load_count += 1

    def predict(self, text: str) -> RawPrediction:
        return self._inner.predict(text)


class BrokenAnalyzer:
    """Analizador que falla al cargar para probar el modo degradado."""

    model_version = "broken-0.1"

    def load(self) -> None:
        raise AnalyzerUnavailable("pesos no disponibles")

    def predict(self, text: str) -> RawPrediction:
        raise AnalyzerUnavailable("pesos no disponibles")


def _client(
    settings: Settings, analyzer: TextAnalyzer, repository: AnalysisRepository
) -> TestClient:
    app = create_app(settings=settings, analyzer=analyzer, repository=repository)
    return TestClient(app)


class TestPredictContract:
    def test_predict_v1(self, client):
        response = client.post(
            "/api/v1/predict",
            json={"text": "Pésimo servicio, estoy enojado", "id": "t-1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == "t-1"
        assert data["sentiment"] == "NEG"
        assert data["emotion"] == "anger"
        assert data["urgent"] is True
        assert data["model_version"] == "demo-lexicon-0.1"
        assert response.headers["X-Request-ID"]

    def test_predict_alias(self, client):
        response = client.post("/predict", json={"text": "Excelente atención"})
        assert response.status_code == 200
        assert response.json()["sentiment"] == "POS"

    def test_predict_rejects_whitespace_with_422(self, client):
        response = client.post("/api/v1/predict", json={"text": "   "})
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_input"
        assert "vacío" in response.json()["detail"]

    def test_predict_rejects_too_long(self, client):
        response = client.post("/api/v1/predict", json={"text": "x" * 2001})
        assert response.status_code == 422

    def test_legacy_analyze_keeps_400(self, client):
        response = client.post("/api/analyze", json={"text": "   "})
        assert response.status_code == 400
        assert response.json()["code"] == "invalid_input"

    def test_request_id_is_echoed(self, client):
        response = client.get("/health", headers={"X-Request-ID": "trace-123"})
        assert response.headers["X-Request-ID"] == "trace-123"

    def test_security_headers_on_html(self, client):
        response = client.get("/")
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
        assert response.headers["Cache-Control"] == "no-store"

    def test_security_headers_skip_csp_on_swagger(self, client):
        response = client.get("/docs")
        assert response.status_code == 200
        assert "Content-Security-Policy" not in response.headers
        assert response.headers["X-Frame-Options"] == "DENY"

    def test_cross_origin_ui_post_is_rejected(self, client):
        response = client.post(
            "/analyze",
            data={"text": "Excelente atención"},
            headers={"Origin": "https://attacker.example"},
        )
        assert response.status_code == 403
        assert response.json()["code"] == "cross_origin"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert client.get("/api/v1/stats").json()["total"] == 0

    def test_same_origin_ui_post_is_allowed(self, client):
        response = client.post(
            "/analyze",
            data={"text": "Excelente atención"},
            headers={"Origin": "http://testserver"},
        )
        assert response.status_code == 200
        assert client.get("/api/v1/stats").json()["total"] == 1

    def test_batch_v1(self, client, sample_csv):
        response = client.post(
            "/api/v1/predict/batch",
            files={"file": ("comments.csv", sample_csv, "text/csv")},
        )
        assert response.status_code == 200
        assert [item["id"] for item in response.json()] == ["1", "2"]

    def test_batch_v1_invalid_is_422(self, client):
        response = client.post(
            "/api/v1/predict/batch",
            files={"file": ("comments.csv", b"id,text\n", "text/csv")},
        )
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_input"

    def test_batch_too_large_is_413(self, settings, analyzer, repository, tmp_path):
        small = settings.model_copy(update={"max_upload_bytes": 512})
        repo = AnalysisRepository(tmp_path / "upload.sqlite3")
        with _client(small, analyzer, repo) as client:
            payload = b"id,text\n1," + b"x" * 600 + b"\n"
            response = client.post(
                "/api/v1/predict/batch",
                files={"file": ("comments.csv", payload, "text/csv")},
            )
        repo.close()
        assert response.status_code == 413
        assert response.json()["code"] == "payload_too_large"

    def test_health_contract(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["model_loaded"] is True
        assert data["contract_version"] == "v1"

    def test_stats_and_history_v1(self, client):
        client.post("/api/v1/predict", json={"text": "Excelente atención"})
        stats = client.get("/api/v1/stats").json()
        history = client.get("/api/v1/analyses?limit=1").json()
        assert stats["total"] == 1
        assert len(history) == 1

    def test_openapi_contains_contract(self, client):
        schema = client.get("/openapi.json").json()
        assert "/api/v1/predict" in schema["paths"]
        assert "/api/v1/predict/batch" in schema["paths"]
        request_schema = schema["components"]["schemas"]["PredictRequest"]
        assert request_schema["properties"]["text"]["maxLength"] == 2000


class TestLifespan:
    def test_model_loads_once(self, settings, repository):
        analyzer = CountingAnalyzer()
        with _client(settings, analyzer, repository) as client:
            client.post("/api/v1/predict", json={"text": "Uno"})
            client.post("/api/v1/predict", json={"text": "Dos"})
        assert analyzer.load_count == 1

    def test_model_unavailable_is_degraded_and_503(self, settings, repository):
        with _client(settings, BrokenAnalyzer(), repository) as client:
            health = client.get("/health").json()
            response = client.post("/api/v1/predict", json={"text": "Hola"})
        assert health["status"] == "degraded"
        assert health["model_loaded"] is False
        assert response.status_code == 503
        assert response.json()["code"] == "model_unavailable"


class TestRawContract:
    def test_raw_prediction_roundtrip(self):
        prediction = RawPrediction(
            sentiment=Sentiment.NEU,
            sentiment_score=0.5,
            emotion=Emotion.OTHERS,
            emotion_score=0.5,
            model_version="test",
        )
        assert prediction.sentiment is Sentiment.NEU


class TestStandardErrors:
    def test_schema_error_has_code(self, client):
        response = client.post("/api/v1/predict", json={"text": ""})
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_input"

    def test_openapi_documents_413_and_503(self, client):
        schema = client.get("/openapi.json").json()
        responses = schema["paths"]["/api/v1/predict"]["post"]["responses"]
        assert "413" in responses
        assert "503" in responses
        assert "422" in responses


class TestExperimentsContract:
    def test_experiments_endpoint(self, client):
        response = client.get("/api/v1/experiments")
        assert response.status_code == 200
        data = response.json()
        assert len(data["runs"]) == 3
        assert data["candidate"]["run_name"] == "sensible-055"
        assert data["candidate"]["meets_urgent_recall"] is False
