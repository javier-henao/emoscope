# =============================================================================
# EmoScope — automatización de tareas
# =============================================================================

SHELL := /bin/bash

.DEFAULT_GOAL := help
.PHONY: help install dev pre-commit-install pre-commit lint format format-check typecheck test test-cov check audit commands contract email-check run frontend mlflow stack docker-check experiments guardian guardian-install engram pdf docx uao-cover informe-cover informe build clean pr-merge

help: ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Sincroniza el entorno virtual e instala dependencias (incluye frontend)
	uv sync --all-groups --extra frontend

dev: install pre-commit-install ## Prepara el entorno de desarrollo (sync + hooks)

pre-commit-install: ## Instala los hooks de pre-commit en el repositorio local
	uv run pre-commit install

pre-commit: ## Ejecuta todos los hooks de pre-commit sobre el repositorio
	uv run pre-commit run --all-files

lint: ## Ejecuta Ruff (lint)
	uv run ruff check .

format: ## Formatea el código con Ruff
	uv run ruff format .

format-check: ## Verifica el formato sin modificarlo
	uv run ruff format --check .

typecheck: ## Verifica los tipos con ty (Astral)
	uv run ty check

test: ## Ejecuta las pruebas
	uv run pytest

test-cov: ## Ejecuta las pruebas con cobertura y exige 90%
	uv run pytest --cov=emoscope --cov-report=term-missing --cov-fail-under=90

check: lint format-check typecheck test ## Verificación completa (lint + formato + tipos + pruebas)

audit: check contract ## Auditoría del estándar, contrato, pruebas y comandos
	uv run python scripts/audit_repo.py
	uv run python scripts/check_commands_doc.py

commands: ## Verifica que docs/COMANDOS.md esté sincronizado
	uv run python scripts/check_commands_doc.py

contract: ## Regenera el contrato OpenAPI en docs/openapi.json
	uv run python scripts/export_openapi.py

email-check: ## Diagnostica Resend y el dominio sin enviar correos
	uv run python scripts/check_email.py

run: ## Levanta la API en http://127.0.0.1:8000
	uv run uvicorn emoscope.api:app --reload --host 127.0.0.1 --port 8000

frontend: ## Levanta Streamlit en http://127.0.0.1:8501
	uv run --extra frontend streamlit run frontend/streamlit_app.py --server.port 8501

mlflow: ## Levanta MLflow UI en http://127.0.0.1:5050
	mkdir -p mlruns/artifacts
	MLFLOW_DISABLE_AGENT_HINT=1 uv run --extra experiments mlflow server --backend-store-uri sqlite:///mlruns/mlflow.db --artifacts-destination ./mlruns/artifacts --host 127.0.0.1 --port 5050

stack: ## Levanta API (8000), Streamlit (8501) y MLflow (5050) a la vez
	./scripts/run_stack.sh

pr-merge: ## Squash merge de un PR y borra la rama (PR=123)
	@test -n "$(PR)" || (echo "Uso: make pr-merge PR=123" && exit 1)
	gh pr merge "$(PR)" --squash --delete-branch

docker-check: ## Construye la imagen, levanta el contenedor y verifica /health
	./scripts/check_docker.sh

experiments: ## Ejecuta los 3 runs de MLflow y actualiza docs/experiments
	MLFLOW_DISABLE_AGENT_HINT=1 uv run --extra experiments python scripts/run_experiments.py

guardian: ## Ejecuta Gentleman Guardian Angel sobre los archivos staged
	GGA_PROVIDER=opencode gga run

guardian-install: ## Instala el hook de GGA (requiere abrir una sesión de agente)
	gga install

engram: ## Verifica el estado de Engram
	engram doctor

pdf: ## Regenera el documento técnico M2 en PDF
	uv run python scripts/build_m2_pdf.py

docx: uao-cover ## Regenera el documento técnico M2 en Word (.docx)
	uv run python scripts/build_m2_docx.py

uao-cover: ## Regenera la portada institucional UAO
	uv run python scripts/build_uao_cover.py

informe-cover: ## Genera la portada UAO del informe final
	uv run python scripts/build_informe_cover.py

informe: informe-cover ## Genera el informe final Word con branding UAO
	uv run python scripts/build_informe_docx.py

build: ## Construye el paquete (sdist + wheel)
	uv build

clean: ## Limpia cachés y artefactos
	rm -rf .pytest_cache .ruff_cache .mypy_cache dist build htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
