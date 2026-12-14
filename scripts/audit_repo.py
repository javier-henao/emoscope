"""Auditoría rápida y no destructiva del repositorio EmoScope."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "CONSTITUTION.md",
    "README.md",
    "AGENTS.md",
    "Makefile",
    "pyproject.toml",
    "uv.lock",
    "Dockerfile",
    "MODEL_CARD.md",
    "RUNBOOK.md",
    "Caddyfile",
    "docker-compose.prod.yml",
    "docs/MODEL_CARD.md",
    "docs/CRONOGRAMA.md",
    "docs/CONTRATO_API.md",
    "docs/openapi.json",
    "frontend/streamlit_app.py",
    ".github/workflows/ci.yml",
    ".pre-commit-config.yaml",
]


def check_files() -> list[str]:
    """Comprueba que existan los archivos obligatorios."""
    missing = [name for name in REQUIRED if not (ROOT / name).is_file()]
    return [f"FALTA {name}" for name in missing]


def check_contract() -> list[str]:
    """Valida que el OpenAPI tenga las rutas v1."""
    path = ROOT / "docs/openapi.json"
    if not path.is_file():
        return ["FALTA docs/openapi.json"]
    schema = json.loads(path.read_text(encoding="utf-8"))
    paths = schema.get("paths", {})
    expected = {
        "/api/v1/predict",
        "/api/v1/predict/batch",
        "/api/v1/health",
        "/api/v1/stats",
        "/api/v1/analyses",
        "/api/v1/experiments",
    }
    return [f"FALTA ruta {item}" for item in expected if item not in paths]


def check_tests() -> list[str]:
    """Cuenta las pruebas y exige al menos 200."""
    result = subprocess.run(
        ["uv", "run", "pytest", "--collect-only"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    tail = (result.stdout + result.stderr).strip().splitlines()
    count = 0
    for line in reversed(tail):
        if "tests collected" in line:
            count = int(line.split()[0])
            break
    if count < 200:
        return [f"Pruebas insuficientes: {count} < 200"]
    return []


def main() -> int:
    """Ejecuta la auditoría y devuelve un código de salida."""
    findings = [*check_files(), *check_contract(), *check_tests()]
    if findings:
        print("Auditoría con hallazgos:")
        for item in findings:
            print(f"  - {item}")
        return 1
    print("Auditoría OK: estructura, contrato y 200+ pruebas verificadas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
