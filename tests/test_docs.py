"""Pruebas de la documentación y de los artefactos de entrega.

No prueban prosa: verifican que existan las evidencias que el M2 promete
(7 capítulos, 12 tickets, 50 puntos, Model Card, PDF, Docker y CI).
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def technical_doc() -> str:
    return read(DOCS / "M2_EmoScope_Documento_Tecnico.md")


@pytest.fixture(scope="module")
def kanban_rows() -> list[dict[str, str]]:
    with (DOCS / "KANBAN.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class TestDeliverables:
    @pytest.mark.parametrize(
        "name",
        [
            "MODEL_CARD.md",
            "CRONOGRAMA.md",
            "BACKLOG_12_TICKETS.md",
            "KANBAN.csv",
            "BENCHMARK.md",
            "M2_EmoScope_Documento_Tecnico.md",
            "M2_EmoScope_Documento_Tecnico.pdf",
        ],
    )
    def test_docs_exist(self, name):
        assert (DOCS / name).is_file()

    def test_readme_is_not_scaffold(self):
        text = read(ROOT / "README.md")
        assert "EmoScope" in text
        assert "make check" in text
        assert "no comercial" in text.lower()
        assert "Primera funcionalidad" not in text

    def test_constitution_is_populated(self):
        text = read(ROOT / "CONSTITUTION.md")
        assert "## 1. Propósito y no-propósito" in text
        assert "FastAPI" in text
        assert "SQLite" in text
        assert "<!--" not in text

    def test_ci_runs_quality_gates(self):
        text = read(ROOT / ".github" / "workflows" / "ci.yml")
        assert "pre-commit" in text
        assert "ty check" in text
        assert "pytest" in text
        assert "ghcr.io/javier-henao/emoscope" in text
        assert "docker-compose.prod.yml" in text
        assert "deploy" in text.lower()
        assert "workflow_dispatch" in text


class TestTechnicalDocument:
    def test_has_seven_numbered_chapters(self, technical_doc):
        chapters = [
            line
            for line in technical_doc.splitlines()
            if line.startswith("# ") and line[2:3].isdigit()
        ]
        assert len(chapters) == 7
        assert chapters[0].startswith("# 1.")
        assert chapters[-1].startswith("# 7.")

    def test_has_cover_material(self):
        pypdf = pytest.importorskip("pypdf")
        reader = pypdf.PdfReader(str(DOCS / "M2_EmoScope_Documento_Tecnico.pdf"))
        cover = reader.pages[0].extract_text() or ""
        assert "Universidad Autónoma de Occidente" in cover
        assert "EmoScope" in cover
        assert "15 de diciembre de 2026" in cover

    @pytest.mark.parametrize(
        "topic",
        [
            "Model Card",
            "Licencia",
            "In / Nice / Out",
            "Gantt",
            "ruta crítica",
            "Riesgos",
            "IEEE",
            "200+ pruebas",
        ],
    )
    def test_required_topics(self, technical_doc, topic):
        assert topic.lower() in technical_doc.lower()

    def test_tables_are_numbered(self, technical_doc):
        captions = [line for line in technical_doc.splitlines() if line.startswith("**Tabla ")]
        assert len(captions) >= 10
        numbers = [caption.split(".")[0] for caption in captions]
        assert len(numbers) == len(set(numbers))

    def test_figures_are_numbered(self, technical_doc):
        captions = [line for line in technical_doc.splitlines() if line.startswith("**Figura ")]
        assert len(captions) >= 2

    def test_pdf_has_pages_and_chapters(self):
        pypdf = pytest.importorskip("pypdf")
        reader = pypdf.PdfReader(str(DOCS / "M2_EmoScope_Documento_Tecnico.pdf"))
        assert len(reader.pages) >= 12
        text = " ".join(page.extract_text() or "" for page in reader.pages)
        for chapter in range(1, 8):
            assert f"{chapter}." in text
        assert "EmoScope" in text
        assert "Model Card" in text


class TestBacklog:
    @pytest.fixture
    def rows(self, kanban_rows):
        return kanban_rows

    def test_twelve_tickets(self, rows):
        assert len(rows) == 12
        assert len({row["id"] for row in rows}) == 12

    def test_fibonacci_points_and_hours(self, rows):
        points = [int(row["points"]) for row in rows]
        hours = [int(row["hours"]) for row in rows]
        assert all(point in {1, 2, 3, 5, 8, 13} for point in points)
        assert sum(points) == 50
        assert sum(hours) == 200
        assert all(hours[index] == points[index] * 4 for index in range(len(rows)))

    def test_owners_and_acceptance(self, rows):
        assert all(row["owner"] for row in rows)
        assert all(len(row["acceptance"]) >= 20 for row in rows)

    def test_dependencies_exist(self, rows):
        ids = {row["id"] for row in rows}
        for row in rows:
            for dependency in filter(None, row["depends_on"].split(",")):
                assert dependency.strip() in ids

    def test_columns_are_valid(self, rows):
        assert {row["column"] for row in rows} <= {
            "Backlog",
            "To do",
            "In progress",
            "Done",
        }
        in_progress = [row for row in rows if row["column"] == "In progress"]
        assert len(in_progress) <= 2

    def test_backlog_document_matches(self):
        text = read(DOCS / "BACKLOG_12_TICKETS.md")
        for number in range(1, 13):
            assert f"ES-{number:02d}" in text
        assert "50 puntos = 200 horas" in text


class TestSchedule:
    def test_gantt_and_cpm(self):
        text = read(DOCS / "CRONOGRAMA.md")
        assert "```mermaid" in text
        assert "gantt" in text
        assert "Ruta crítica (CPM)" in text
        assert "Holgura" in text
        assert "ES-01" in text and "ES-12" in text

    def test_critical_path_is_explicit(self):
        text = read(DOCS / "CRONOGRAMA.md")
        assert "ES-01 → ES-02 → ES-03 → ES-05 → ES-09 → ES-11" in text


class TestModelCard:
    def test_license_and_metrics(self):
        text = read(DOCS / "MODEL_CARD.md")
        assert "0.560" in text
        assert "0.705" in text
        assert "non-commercial" in text.lower()
        assert "435 MB" in text
        assert "2 GB" in text
        assert "bcd6835f4d1ab1a061bd7437c9d762623c8437ad" in text
        assert "a2cc0f67ebd705c55191e25a05ba23d885fcc09b" in text

    def test_scope_excludes_training(self):
        text = read(DOCS / "MODEL_CARD.md")
        assert "Fuera de alcance" in text
        assert "fine-tuning" in text.lower()


class TestPackaging:
    def test_dockerfile_is_non_root_and_healthy(self):
        text = read(ROOT / "Dockerfile")
        assert "USER appuser" in text
        assert "HEALTHCHECK" in text
        assert "uv sync --frozen --no-dev" in text
        assert "uvicorn" in text
        assert "COPY docs/experiments ./docs/experiments" in text

    def test_compose_has_volume_and_healthcheck(self):
        text = read(ROOT / "docker-compose.yml")
        assert "emoscope-data:/app/data" in text
        assert "healthcheck" in text
        assert "8000:8000" in text
        prod = read(ROOT / "docker-compose.prod.yml")
        assert "EMOSCOPE_RESEND_API_KEY" in prod
        assert "EMOSCOPE_EMAIL_ENABLED" in prod

    def test_make_targets(self):
        text = read(ROOT / "Makefile")
        for target in ("check:", "run:", "pdf:", "test:"):
            assert target in text
