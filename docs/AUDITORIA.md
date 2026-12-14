# Auditoría — refactor de contrato y frontend

**Fecha:** 2026-12-08 · **Alcance:** API FastAPI, frontend, contrato, pruebas y
herramientas de agente. Sin cambios en el repositorio remoto.

> La revisión de seguridad, cabeceras, idioma, PII y evidencia de 2026-12-11 está
> en [`AUDITORIA_FORENSE.md`](./AUDITORIA_FORENSE.md).

## 1. Auditoría del estándar (jan-project-standard)

Comando no destructivo:

```bash
python3 ~/.agents/skills/jan-project-standard/scripts/new_project.py --path . --audit
```

Resultado: **17 OK · 8 DIFIERE · 0 FALTA**. Los `DIFIERE` son personalizaciones
deliberadas, no carencias:

| Archivo | Diferencia intencional |
|---|---|
| `.github/workflows/ci.yml` | Job de Docker/smoke test y `uv sync --all-groups`. |
| `.gitignore` | Datos locales, PDF/Word y temporales de Word. |
| `AGENTS.md` | Reglas de contrato, Engram, Spec Kit y GGA. |
| `CONSTITUTION.md` | Decisiones y alcance propios de EmoScope. |
| `Makefile` | Targets `audit`, `contract`, `frontend`, `pdf`, `docx`, `guardian`. |
| `README.md` | Producto, API v1, Streamlit y documentación M2. |
| `docs/README.md` | Índice real de documentos y figuras. |
| `pyproject.toml` | Extras `ml` y `frontend`, Ruff/ty/pytest. |

No se usó `--force`; no se borró trabajo existente.

## 2. Auditoría del contrato

- Paquete `src/emoscope/api/` con `contracts.py`, `errors.py`, `routes.py`,
  `app.py`.
- OpenAPI generado en `docs/openapi.json` con `/api/v1/predict`,
  `/api/v1/predict/batch`, `/api/v1/health`, `/api/v1/stats` y
  `/api/v1/analyses`.
- Alias legados conservados y marcados `deprecated=True`.
- Errores: 422/400 de entrada, 413 de tamaño, 503 de modelo, 500 solo para
  fallos no controlados.
- Carga única del modelo en `lifespan`; health degradado si falla.
- `X-Request-ID` en todas las respuestas.
- UI Streamlit sin imports de `emoscope`; solo HTTP.

## 3. Auditoría UX/UI

Aplicando `frontend-design` + `ui-ux-pro-max`:

| Criterio | Resultado |
|---|---|
| Mobile-first 320/375/768/1440 | CSS con `@media (min-width: 48em)` y layout fluido. |
| Foco visible | `:focus-visible` con outline de 3 px y offset. |
| Teclado / lector de pantalla | Skip link, labels explícitos, `aria-live` en resultado. |
| Contraste | Texto principal 15.69:1; muted 5.15:1; acento 4.94:1 sobre papel. |
| Touch targets | Botones/inputs ≥ 3 rem (~48 px). |
| Modo oscuro | `prefers-color-scheme: dark` con tokens propios. |
| Movimiento reducido | `prefers-reduced-motion: reduce`. |
| Errores | Formularios con `role="alert"`; Streamlit muestra API caída. |
| Dependencia de JS | Ninguna en la UI Jinja; Streamlit es opcional. |

Riesgo residual: el contraste de textos secundarios sobre el panel vino se revisó
por mezcla de color; si se cambia la paleta, volver a medir.

## 4. Pruebas y evidencia

- **746 pruebas** en verde (`make check`).
- 15 pruebas nuevas de contrato/lifespan en `tests/test_contract.py`.
- `make audit` verifica estructura, rutas OpenAPI y 200+ pruebas.
- `make contract` regenera el JSON sin edición manual.
- `pre-commit` ejecuta higiene, Ruff, formato y `uv-lock`.

## 5. Herramientas de agente

- **Engram 3.7.2:** `engram setup opencode`, `engram init emoscope`,
  `engram doctor` OK. `.engram/config.json` versionado.
- **Spec Kit 1.4.8:** `uv tool install specify-cli` + `specify init .` con
  integración OpenCode; feature en `specs/001-api-contract-frontend/`.
- **Guardian Angel 2.10.1:** `.gga` configurado con `PROVIDER="opencode"`;
  `make guardian` revisó el snapshot y devolvió **STATUS: PASSED**. El hook no
  se instala por defecto.
- **Gentle-AI 5.2.0:** instalado; `gentle-ai doctor` reporta 5 OK y 2 avisos
  porque no se ejecutó `gentle-ai install` para no sobrescribir OpenCode.

## 6. MLflow y evaluación

- MLflow 3.18 instalado en el extra `experiments`.
- Experimento `emoscope-urgency-v1` con **3 runs comparables** sobre 60 comentarios sintéticos.
- Parámetros, métricas, predicciones, matrices de confusión, subgrupos y dataset registrados.
- Candidato `sensible-055` registrado como `emoscope-analyzer` versión 1, alias `candidate`.
- `predictions.csv` guarda el texto después de `redact_pii`; no se versionan correos, teléfonos, nombres, direcciones ni cédulas.
- La UI lee `/api/v1/experiments`; no accede al sistema de archivos ni importa MLflow.
- El candidato tiene recall urgente 0,824 y no cumple el objetivo 0,85; se queda en
  `candidate`, no en `production`.
- Subgrupos: canal `app` y clientes nuevos tienen recall 0,667, frente a 1,000 en
  `web`/recurrentes. El promedio global no es suficiente.
- Salidas versionadas en `docs/experiments/`; el backend local `mlruns/` no se versiona.
- Detalle: [`MLFLOW.md`](./MLFLOW.md).

## 7. Pendientes conscientes

- Benchmark real de Transformers (protocolo en `docs/BENCHMARK.md`).
- Muestra etiquetada de una empresa real; la línea base sigue siendo hipótesis.
- gRPC: documentado como evolución M3; el MVP usa REST.
- Publicación en GitHub: repositorio privado `javier-henao/emoscope` con PRs y CI. La protección técnica de `main` queda pendiente porque GitHub Free no la permite en privado; se aplica por proceso.
- Revisión GGA con un agente autenticado antes de un PR real.
