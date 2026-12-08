# EmoScope Constitution (Spec Kit)

> La fuente única de verdad es [`../../CONSTITUTION.md`](../../CONSTITUTION.md).
> Este resumen existe para que Spec Kit tenga un punto de entrada estable.

## Core Principles

### I. Contrato primero
La API se define con modelos Pydantic y OpenAPI antes de la UI. Un cambio
incompatible incrementa la versión del contrato; los alias legados no se rompen
en silencio.

### II. Una sola carga del modelo
El analizador se carga en el `lifespan` de FastAPI y se reutiliza. La UI no
importa el modelo ni preprocesa texto.

### III. Evidencia reproducible
`make check`, `make audit` y 200+ pruebas deben pasar. El contrato se regenera
con `make contract` y no se edita a mano.

### IV. Privacidad y revisión humana
El texto se enmascara antes de persistir. La urgencia es una recomendación, no
una decisión automática. No se guardan datos reales ni pesos en Git.

### V. Licencia explícita
El código es MIT; los pesos de `pysentimiento` son académicos/no comerciales.
Cualquier uso comercial requiere cambiar de modelo y revisar la licencia.

## Development Workflow

- Rama corta + PR + revisión cuando exista remoto.
- `uv` como gestor único; Ruff, ty, pytest y pre-commit.
- Especificación en `specs/<feature>/spec.md`, plan y tareas.
- Engram conserva decisiones; Guardian Angel revisa los cambios staged.

## Quality Gates

- 329 pruebas y `make check` en verde.
- `make audit` en verde.
- `docs/openapi.json` sincronizado.
- Sin secretos, datos personales ni artefactos pesados.
