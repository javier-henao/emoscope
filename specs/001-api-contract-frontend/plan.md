# Implementation Plan: Contrato de IA y frontend desacoplado

**Branch**: `001-api-contract-frontend` | **Date**: 2026-12-08 | **Spec**: [spec.md](./spec.md)

## Summary

Refactorizar la API en un paquete `emoscope.api` con contratos Pydantic,
`lifespan` para cargar el modelo una vez, rutas v1 y alias legados. Añadir un
cliente Streamlit que solo consume HTTP, un artefacto OpenAPI versionado y
herramientas de auditoría (Spec Kit, Engram, Guardian Angel) sin publicar el
repositorio.

## Technical Context

**Language/Version**: Python 3.13
**Primary Dependencies**: FastAPI, Pydantic v2, Jinja2, Uvicorn, Streamlit (extra `frontend`), httpx
**Storage**: SQLite local con `AnalysisRepository`
**Testing**: pytest, TestClient, 575 pruebas
**Target Platform**: macOS/Linux, navegador móvil y escritorio
**Project Type**: web service + UI server-side + cliente Streamlit opcional
**Performance Goals**: p95 <= 1,5 s por comentario en CPU; lote 500 <= 60 s
**Constraints**: sin generación de texto, sin fine-tuning, licencia de pesos no comercial
**Scale/Scope**: MVP académico, un proceso, 12 tickets

## Constitution Check

- Contrato primero y versionado: PASS.
- `uv` como gestor único: PASS.
- 200+ pruebas y `make check`: PASS (575).
- Sin secretos, datos reales ni pesos: PASS.
- Licencia y Model Card: PASS.
- UI mobile-first y revisión humana: PASS.

## Project Structure

```text
src/emoscope/api/
├── __init__.py
├── app.py          # composición, lifespan, middleware, handlers
├── contracts.py    # Pydantic/OpenAPI
├── errors.py       # errores estables
└── routes.py       # UI + API v1 + alias legados
frontend/
└── streamlit_app.py
specs/001-api-contract-frontend/
├── spec.md
├── plan.md
├── tasks.md
└── contracts/README.md
docs/
├── CONTRATO_API.md
└── openapi.json
```

## Phases

1. Contratos y errores.
2. App factory + lifespan + middleware.
3. Rutas v1 y compatibilidad.
4. UI Streamlit y rediseño Jinja.
5. OpenAPI, auditoría y documentación.
6. Pruebas y verificación.

## Risks

- Romper alias legados: se cubren con pruebas.
- Duplicar la carga del modelo: `lifespan` + prueba de conteo.
- UI acoplada al modelo: Streamlit no importa `emoscope`.
- Desincronizar el contrato: `make contract` + `make audit`.
