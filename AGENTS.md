# AGENTS — EmoScope

> Contexto del proyecto para sesiones con asistentes LLM (OpenCode, Antigravity,
> GitHub Copilot CLI, Claude Code, etc.). Trackeado al repositorio.

## Proyecto

Plataforma de análisis de sentimiento y emoción para priorizar comentarios de clientes en español.

> 📘 La verdad técnica central —propósito, stack, estructura, convenciones, decisiones y
> flujo de trabajo— vive en [`CONSTITUTION.md`](./CONSTITUTION.md). **Léela antes de
> operar.** Ante cualquier cambio arquitectónico, tecnológico o de proceso, actualízala
> en el mismo commit.

---

## Reglas de trabajo

- **Contrato primero:** la API se define en `src/emoscope/api/contracts.py` y se
  publica en `docs/openapi.json`; la UI no importa el modelo.
- **Una carga:** el modelo se carga en el `lifespan`; no lo cargues dentro de
  una ruta ni en la UI.
- **Errores:** entrada inválida -> 422/400; archivo grande -> 413; modelo
  caído -> 503. Una entrada inválida nunca debe producir 500.
- **Privacidad:** el texto se enmascara antes de persistir; no uses datos reales
  en pruebas ni commits.
- **Seguridad:** las cabeceras y la validación de `Origin` viven en el middleware;
  no agregues JavaScript inline (la CSP solo permite `/static`).
- **Email:** solo se envía desde una acción manual, con CSRF y consentimiento para
  clientes; nunca guardes el correo crudo ni el cuerpo en SQLite.
- **Evidencia:** `make check` y `make audit` antes de cerrar un cambio.
- **Comandos vivos:** si cambia un target, script, extra, endpoint o variable de entorno,
  actualiza `docs/COMANDOS.md` en el mismo commit; `make commands` lo verifica.
- **Remoto:** `javier-henao/emoscope` es privado. No hagas push directo a `main`;
  trabaja en una rama y abre un PR.

## Flujo Diario (rama + PR)

```bash
# 1. Sincronizar main
git switch main
git pull --prune

# 2. Crear rama
git switch -c feat/mi-cambio

# 3. Verificación completa
make check
make audit
make commands

# 4. Commit y push de la rama
git add -A
git commit -m "tipo: mensaje descriptivo"
git push -u origin feat/mi-cambio

# 5. PR y merge con borrado de rama
gh pr create --base main --fill
make pr-merge PR=<número>
```

La guía completa está en [`docs/TRABAJO_EN_EQUIPO.md`](./docs/TRABAJO_EN_EQUIPO.md).

**Convención de commits:** [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` — nueva funcionalidad
- `fix:` — corrección de bug
- `docs:` — documentación
- `refactor:` — refactorización
- `style:` — formato, linting (sin cambio de lógica)
- `test:` — pruebas
- `chore:` — mantenimiento o configuración

---

## Comandos del proyecto (`make`)

```bash
make help      # lista los objetivos disponibles
make dev       # entornos + hooks de pre-commit
make check     # lint + formato + tipos + 734 pruebas
make lint      # Ruff (lint)
make format    # Ruff (formato)
make test      # pytest
make run       # API en http://127.0.0.1:8000 (modo demo)
make frontend  # UI Streamlit en http://127.0.0.1:8501
make stack     # API + Streamlit + MLflow en 8000/8501/5050
make pr-merge  # squash merge de un PR y borra la rama (PR=123)
make contract  # regenera docs/openapi.json
make email-check # diagnostica Resend sin enviar correos
make audit     # auditoría de estructura, contrato y pruebas
make mlflow    # MLflow UI en http://127.0.0.1:5050
make experiments # 3 runs MLflow + Model Registry
make guardian  # revisión GGA de archivos staged
make pdf       # regenera el documento técnico M2
make docx      # regenera la versión Word del documento M2
```

> ⚠️ **Regla dura:** toda gestión de dependencias y entornos pasa por `uv`. Está
> **prohibido** `pip` y `requirements.txt`.

---

## Búsqueda de código: `tgrep`

Si [`tgrep`](https://github.com/microsoft/tgrep) está instalado, úsalo para búsquedas de
código en lugar de `grep` o `find` (índice de trigramas en `.tgrep/`, ignorado por Git):

```bash
tgrep -- "patrón" .            # búsqueda regex (usa -- antes del patrón)
tgrep -F -- "simbolo" .        # coincidencia literal
tgrep -t py -- "def " .        # filtrar por tipo de archivo
tgrep -g "src/**" -- "kw" .    # filtrar por ruta
tgrep -l -- "import torch" .   # listar archivos coincidentes
tgrep index .                  # (re)indexar
```

En OpenCode la preferencia se aplica automáticamente mediante la regla
[`.opencode/rules/tgrep.md`](./.opencode/rules/tgrep.md).

---

## Estructura y convenciones

- `src/emoscope/` — código del paquete (src-layout).
- `tests/` — 734 pruebas con `pytest` (patrón AAA).
- `src/emoscope/api/` — contrato, API v1 y paquete `ui/` de páginas server-side.
- `src/emoscope/insights/` — Radar de Relación, NPS lateral y estadística.
- `src/emoscope/emailer.py` — Resend, render, rate limit e idempotencia.
- `frontend/` — cliente Streamlit que solo consume HTTP.
- `specs/` — especificaciones Spec Kit de la feature.
- `data/evaluation/` — muestra sintética etiquetada para MLflow.
- `docs/experiments/` — comparación versionada de los tres runs.
- `src/emoscope/evaluation.py` — métricas, subgrupos y latencia sin sklearn.
- `docs/` — Model Card, cronograma, backlog, Kanban, benchmark, contrato y PDF/Word M2.
- `.gga` — configuración de Guardian Angel; `AGENTS.md` es el archivo de reglas.
- `templates/` y `static/` — UI mobile-first separada por páginas; `theme.js`
  solo persiste el tema y el análisis/revisión funcionan sin JavaScript.
- `CONSTITUTION.md` — fuente única de verdad.
- **Licencia:** código MIT; pesos de `pysentimiento` solo académicos/no comerciales.
- Estilo impuesto por **Ruff** (`line-length = 100`, comillas dobles).
- Idioma: UI, comentarios y commits en español; identificadores en inglés.
