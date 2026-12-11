"""Exporta el contrato OpenAPI versionado a docs/openapi.json."""

from __future__ import annotations

import json
from pathlib import Path

from emoscope.api import create_app
from emoscope.config import Settings
from emoscope.inference import DemoAnalyzer
from emoscope.repository import AnalysisRepository

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "openapi.json"


def main() -> None:
    """Genera el JSON y libera el repositorio en memoria."""
    settings = Settings(model_mode="demo", database_path=":memory:")
    repository = AnalysisRepository(":memory:")
    app = create_app(settings=settings, analyzer=DemoAnalyzer(), repository=repository)
    schema = app.openapi()
    OUT.write_text(
        json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    repository.close()
    print(f"Contrato exportado: {OUT}")


if __name__ == "__main__":
    main()
