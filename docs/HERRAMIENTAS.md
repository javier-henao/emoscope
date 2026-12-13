# Herramientas del entorno

Este documento registra las herramientas instaladas o configuradas para el
flujo de trabajo de EmoScope. No reemplaza `CONSTITUTION.md`: solo documenta
cómo se montaron y cómo se reproducen.

## Resumen

| Herramienta | Versión | Estado | Uso |
|---|---:|---|---|
| Engram | 3.7.2 | Configurado en OpenCode | Memoria persistente entre sesiones |
| Spec Kit | 1.4.8 | Inicializado en `.specify/` | Especificación, plan y tareas |
| Guardian Angel (`gga`) | 2.10.1 | Configurado en `.gga` | Revisión AI de archivos staged |
| Gentle-AI | 5.2.0 | Instalado, sin agentes configurados | Entorno de agentes y RDD/ODD |
| FastAPI | 0.115+ | En uso | Contrato HTTP `/api/v1` |
| MLflow | 3.18 | 3 runs + registry local | Experimentos, artefactos y candidato |

## Engram

```bash
brew install gentleman-programming/tap/engram
engram setup opencode          # plugin + MCP en OpenCode
cd ~/Desktop/EmoScope
engram init emoscope           # .engram/config.json
engram doctor                  # diagnóstico
```

- La base local vive en `~/.engram/engram.db`; no se versiona.
- `.engram/config.json` solo declara el nombre del proyecto.
- El agente debe usar `mem_current_project`, `mem_context`, `mem_search` y
  `mem_save`; no se guardan transcripciones completas.
- Si el MCP no está expuesto, reiniciar OpenCode y comprobar
  `opencode mcp list`.

## Spec Kit

```bash
uv tool install specify-cli
cd ~/Desktop/EmoScope
specify init . --force --non-interactive --integration opencode
```

Artefactos:

```text
.specify/                         # plantillas, constitución de Spec Kit, integración
.opencode/commands/speckit.*.md   # comandos del agente
specs/001-api-contract-frontend/  # spec, plan, tasks y contratos
```

La feature de este cambio es **`001-api-contract-frontend`**:

- [`specs/001-api-contract-frontend/spec.md`](../specs/001-api-contract-frontend/spec.md)
- [`specs/001-api-contract-frontend/plan.md`](../specs/001-api-contract-frontend/plan.md)
- [`specs/001-api-contract-frontend/tasks.md`](../specs/001-api-contract-frontend/tasks.md)

Comandos esperados en OpenCode: `/speckit.specify`, `/speckit.plan`,
`/speckit.tasks`, `/speckit.implement`, `/speckit.analyze`.

## Guardian Angel (GGA)

```bash
brew install gentleman-programming/tap/gga
cd ~/Desktop/EmoScope
gga init          # crea .gga
GGA_PROVIDER=opencode gga run   # revisa archivos staged
make guardian                   # mismo comando
make guardian-install  # hook pre-commit (opcional)
```

`.gga` declara `PROVIDER="opencode"`; si `gga config` no lo detecta, usa `GGA_PROVIDER=opencode`. Revisa Python/TOML/Markdown/YAML/CSS/HTML y, revisa Python/TOML/Markdown/YAML/CSS/HTML y excluye `.venv`, datos, PDF/Word y pesos. `AGENTS.md` es el archivo de reglas.
El hook no se instala por defecto para no bloquear commits sin una sesión de
agente disponible. La revisión manual del snapshot devolvió `STATUS: PASSED`.

> En macOS, GGA requiere Bash 5 para leer `.gga` (Bash 3.2 no conserva las
> variables de `source <(...)`). `brew install bash` resuelve el problema.

## Gentle-AI

```bash
brew install gentleman-programming/tap/gentle-ai
gentle-ai doctor
```

`gentle-ai doctor` reporta 5 checks OK y 2 advertencias porque no se ejecutó
`gentle-ai install` (no hay agentes configurados). Se dejó así para no
sobrescribir la configuración de OpenCode que el usuario ya usa. Si se desea:

```bash
gentle-ai install   # interactivo: elige agentes/componentes
```

## MLflow

```bash
uv sync --extra experiments
make mlflow       # terminal 1: UI en :5050
make experiments  # terminal 2: 3 runs + Model Registry
```

La guía completa y el candidato están en [`MLFLOW.md`](./MLFLOW.md). El backend
local vive en `mlruns/` y no se versiona; los resultados comparables se exportan a
`docs/experiments/`.

## Contrato y auditoría

```bash
make contract   # docs/openapi.json desde Pydantic
make audit      # estructura + contrato + 200+ pruebas
make check      # lint + formato + tipos + pruebas
```

## Regla de convivencia

Ninguna de estas herramientas debe borrar configuración existente. Los cambios
se hacen de forma aditiva y se revisan antes de commit. El repositorio remoto es
privado: <https://github.com/javier-henao/emoscope>. El flujo de ramas, PRs y
merge está en [`TRABAJO_EN_EQUIPO.md`](./TRABAJO_EN_EQUIPO.md).
