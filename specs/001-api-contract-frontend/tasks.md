# Tasks: Contrato de IA y frontend desacoplado

**Input**: [spec.md](./spec.md) · [plan.md](./plan.md)

## Phase 1 — Contrato

- [x] T001 Crear `src/emoscope/api/contracts.py` con `PredictRequest`, `PredictionResponse`, `HealthResponse`, `StatsResponse`.
- [x] T002 Crear `src/emoscope/api/errors.py` con errores estables (`invalid_input`, `payload_too_large`, `model_unavailable`).
- [x] T003 Añadir `max_upload_bytes` a `Settings`.

## Phase 2 — App y rutas

- [x] T004 Convertir `api.py` en paquete `api/` con `app.py` y `__init__.py`.
- [x] T005 Implementar `lifespan` con carga única y health degradado.
- [x] T006 Implementar `/api/v1/predict`, `/api/v1/predict/batch`, `/api/v1/health`, `/api/v1/stats`, `/api/v1/analyses`.
- [x] T007 Mantener `/api/analyze`, `/api/batch`, `/health`, `/api/stats`, `/api/analyses` como alias legados.
- [x] T008 Añadir `X-Request-ID`, CORS local y handlers 413/422/503.

## Phase 3 — Frontend

- [x] T009 Rediseñar Jinja/CSS con identidad de mesa de triage, mobile-first y foco visible.
- [x] T010 Crear `frontend/streamlit_app.py` que consume solo HTTP.
- [x] T011 Añadir extra `frontend` y target `make frontend`.

## Phase 4 — Evidencia

- [x] T012 Crear `scripts/export_openapi.py` y `docs/openapi.json`.
- [x] T013 Crear `docs/CONTRATO_API.md`.
- [x] T014 Añadir `scripts/audit_repo.py` y `make audit`.
- [x] T015 Crear especificación Spec Kit en `specs/001-api-contract-frontend/`.
- [x] T016 Configurar `.gga` para Guardian Angel.
- [x] T017 Documentar Engram, Spec Kit y Gentle-AI en `docs/HERRAMIENTAS.md`.

## Phase 5 — Verificación

- [x] T018 Añadir `tests/test_contract.py` (15 pruebas nuevas).
- [x] T019 Ejecutar `make check`, `make audit` y `pre-commit`.
- [x] T020 Actualizar README, CONSTITUTION, AGENTS y conteo de pruebas.
