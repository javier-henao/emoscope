# CONSTITUTION — EmoScope

> **Verdad central del proyecto.** Este documento define el propósito, el alcance,
> el stack, la estructura, las convenciones y el flujo de trabajo de EmoScope. Si
> algo aquí contradice al código, el código manda **y este archivo se actualiza en
> el mismo commit**.

> ⚠️ **Directiva de mantenimiento:** todo cambio significativo (funcionalidad,
> arquitectura, dependencia, modelo o proceso) se refleja aquí antes de fusionar
> el Pull Request.

---

## 0. Identidad

| Campo | Valor |
|---|---|
| **Nombre** | EmoScope |
| **Descripción** | Análisis de sentimiento y emoción para priorizar comentarios de clientes en español. |
| **Repositorio** | `https://github.com/javier-henao/emoscope` (privado) |
| **Equipo** | Daniela Olave Alarcón (Scrum Master/UX), Jorge Enrique Gutiérrez Ramírez (ML/Data), Javier Henao Hernández (PO/lead). |
| **Autoría del código** | Daniela Olave Alarcón, Jorge Enrique Gutiérrez Ramírez y Javier Henao Hernández. |
| **Licencia del código** | MIT |
| **Licencia de los pesos** | Académica, de investigación y no comercial (pysentimiento/TASS 2020). |
| **Rama principal** | `main` |
| **Estado** | MVP local funcional; contrato v1, UI Streamlit opcional, 3 runs MLflow, Model Registry y 734 pruebas. |

## 1. Propósito y no-propósito

### Propósito

Convertir comentarios de clientes en una señal operativa: sentimiento, emoción y
una prioridad explícita para que un agente revise primero las quejas urgentes.
EmoScope es una herramienta de **triaje asistido**, no un oráculo.

### No-propósito

- No reemplaza la decisión de una persona ni responde automáticamente al cliente.
- No entrena ni ajusta modelos en el MVP: consume pesos preentrenados.
- No genera texto libre ni usa un LLM generativo.
- No diagnostica condiciones clínicas, legales o financieras.
- No es un producto comercial mientras la licencia de los pesos no lo permita.

## 2. Alcance

### Dentro del alcance (MVP)

- Analizar un comentario individual, un lote CSV `id,text` o varios comentarios
  pegados (uno por línea; máximo 500 en ambos lotes).
- Validar que el comentario esté en español antes de inferir; se rechaza solo si
  otro idioma se detecta con claridad.
- Clasificar sentimiento (`POS`/`NEU`/`NEG`) y emoción (6 Ekman + `others`).
- Aplicar la regla de urgencia y mostrar su motivo.
- Enmascarar correos, teléfonos, nombres, direcciones y documentos antes de persistir.
- Guardar historial SQLite, paginar de 12 en 12, filtrar urgentes, pendientes y
  revisados, marcar un análisis como revisado (con deshacer), calcular
  estadísticas y exportar todo el historial a CSV seguro para Excel (solo UI).
- Borrar todo el historial desde la UI con confirmación, POST y token CSRF.
- Enviar informes internos o respuestas a clientes con Resend, siempre de forma
  manual, con consentimiento, CSRF, rate limit e idempotencia.
- UI mobile-first con Jinja2 y Atkinson Hyperlegible, selector de tema
  claro/oscuro/sistema persistido, foco visible y teclado.
- Cabeceras de seguridad, validación de `Origin` y CSRF en acciones destructivas.
- API JSON, Docker, CI y suite de 200+ pruebas.

### Fuera del alcance (por ahora)

- Fine-tuning o entrenamiento propio (posible M4, sujeto a datos y licencia).
- Autenticación, multiusuario, multi-tenant y alta disponibilidad.
- Integraciones en vivo con redes sociales o CRM.
- Idiomas distintos al español.
- Despliegue comercial mientras la licencia sea no comercial.
- gRPC y microservicios: se evalúan en M3 si el curso lo exige.

## 3. Stack técnico

| Categoría | Tecnología |
|---|---|
| Lenguaje | Python 3.13+ |
| Entornos y dependencias | [`uv`](https://docs.astral.sh/uv/) + `uv.lock` |
| Build backend | `uv_build` (src-layout) |
| Paquete | `emoscope` |
| Web | FastAPI + Jinja2 + Uvicorn (contrato v1) |
| UI | HTML/CSS mobile-first; Streamlit opcional (extra `frontend`) |
| Inferencia | pysentimiento/RoBERTuito (extra `ml`) o léxico `demo` |
| Persistencia | SQLite tras la interfaz `AnalysisRepository` |
| Tipado | [`ty`](https://github.com/astral-sh/ty) |
| Pruebas | pytest + pytest-cov |
| Lint / formato | Ruff |
| Hooks | pre-commit |
| CI | GitHub Actions |
| Contenedores | Docker + docker-compose |

> ⚠️ **Regla dura:** toda gestión de dependencias y entornos pasa por `uv`. Está
> prohibido `pip` y `requirements.txt`.

## 4. Estructura del repositorio

```text
EmoScope/
├── src/emoscope/
│   ├── api/              # paquete: app, contratos, errores y rutas
│   │   ├── app.py        # factory, lifespan, middleware, handlers
│   │   ├── contracts.py  # Pydantic/OpenAPI
│   │   ├── errors.py     # errores HTTP estables
│   │   ├── routes.py     # API v1 + alias legados
│   │   └── ui/           # páginas server-side y paginación
│   ├── service.py        # orquestación: inferencia → urgencia → PII → historial
│   ├── insights/         # Radar de Relación, NPS lateral y estadística
│   ├── emailer.py        # Resend, render, rate limit e idempotencia
│   ├── inference.py      # protocolo TextAnalyzer, DemoAnalyzer, TransformersAnalyzer
│   ├── evaluation.py     # métricas, subgrupos y latencia
│   ├── mlflow_model.py   # pyfunc registrable en MLflow
│   ├── urgent.py         # regla de urgencia y motivo
│   ├── privacy.py        # enmascarado de PII
│   ├── language.py       # detección de español con Lingua (todos los idiomas)
│   ├── csv_ingest.py     # validación de CSV, texto pegado y límites
│   ├── history_export.py # CSV del historial: BOM, anti-fórmulas y streaming
│   ├── repository.py     # SQLite, paginación, estadísticas y entregas
│   ├── model_card.py     # metadatos y licencia de los modelos
│   ├── domain.py         # Analysis, Emotion, Sentiment, Urgency
│   ├── config.py         # Settings con prefijo EMOSCOPE_
│   └── __main__.py       # entrada local
├── frontend/             # Streamlit que consume solo HTTP
├── templates/            # dashboard, analyze, history, detail, email, radar y modelo
├── static/               # app.css, relationship.css, theme.js y fuentes locales
├── tests/                # 734 pruebas AAA
├── specs/                # especificaciones Spec Kit
├── data/evaluation/      # muestra sintética etiquetada (60 filas)
├── docs/                 # Model Card, contrato, auditoría, MLflow, PDF/Word M2
├── docs/experiments/     # comparación de runs, matrices y candidato
├── scripts/              # figuras, OpenAPI, auditoría y documentos
├── .gga                  # reglas de Guardian Angel
├── .engram/              # identidad local para Engram
├── .github/              # CI, PR/issue templates, labels, Dependabot
├── Dockerfile            # usuario no-root + healthcheck
├── docker-compose.yml    # app + volumen SQLite
├── CONSTITUTION.md       # este archivo
├── Makefile              # install, run, check, pdf
└── pyproject.toml        # metadatos, dependencias y configuración
```

## 5. Convenciones de código

- **Estilo:** PEP 8 + PEP 257, impuesto por Ruff (`line-length = 100`, comillas dobles).
- **Tipado:** anotaciones en funciones y firmas públicas; `from __future__ import annotations`.
- **Nomenclatura:** `snake_case` (funciones/variables), `PascalCase` (clases),
  `UPPER_CASE` (constantes).
- **Docstrings:** en módulos, clases y funciones públicas.
- **Pruebas:** pytest con patrón **AAA**; un caso por comportamiento; nombres en
  español claros; datos sintéticos.
- **Idioma:** UI, documentación y commits en español; identificadores en inglés.
- **Invariantes del dominio:**
  - `Analysis` es inmutable (`frozen=True`) y valida id, texto, scores y `urgent`.
  - Los scores siempre están en `[0, 1]`; un booleano no es un score válido.
  - La urgencia es determinista y explicable: nunca se infiere “porque sí”.
  - El texto persistido se enmascara salvo que `EMOSCOPE_REDACT_PII=false`:
    correos, teléfonos, direcciones, cédulas con puntos/espacios/sin separadores y
    nombres tras «soy», «me llamo» o «mi nombre es». Las cifras de precio, hora o
    espera no se ocultan cuando el contexto lo indica.
  - El repositorio no guarda CSV ni archivos originales.
  - La validación de idioma ocurre en el servicio, antes de la inferencia. Lingua
    compara todos sus idiomas y solo se rechaza cuando otro idioma se detecta con
    claridad; los marcadores léxicos de español protegen préstamos como «el
    delivery». Los textos rechazados no se guardan ni alteran estadísticas.
- **Prohibido:** lógica de negocio en templates, acceso a SQLite desde la API,
  secretos o datos reales en Git, y descargar modelos durante las pruebas.

## 6. Calidad y automatización

| Herramienta | Rol | Comando |
|---|---|---|
| `uv` | Entornos y dependencias | `uv sync` |
| Ruff | Lint + formato | `make lint` / `make format` |
| `ty` | Tipos | `make typecheck` |
| pytest | Pruebas | `make test` |
| pre-commit | Hooks | `make pre-commit` |
| GitHub Actions | CI | `.github/workflows/ci.yml` |

- `make check` debe estar en verde antes de cada commit relevante.
- `filterwarnings = ["error"]`: las advertencias se corrigen, no se silencian.
- No se usa `--no-verify` salvo causa documentada.
- La CI debe estar en verde antes de fusionar un PR.
- Toda dependencia nueva entra con `uv add`/`uv add --dev`; `uv.lock` se versiona.
- El contrato vive en `src/emoscope/api/contracts.py`; se exporta con `make contract` a `docs/openapi.json`.
- `make audit` verifica estructura, rutas del contrato, 200+ pruebas y que
  `docs/COMANDOS.md` cubra targets, scripts, extras, endpoints y variables de entorno.
- Todo cambio de comando, script, extra, endpoint o variable actualiza `docs/COMANDOS.md`.
- Engram conserva decisiones; Spec Kit documenta la feature; GGA revisa archivos staged.

## 7. Repositorio y Git

- **Remoto:** `https://github.com/javier-henao/emoscope` (privado).
- **Rama principal:** `main` estable, con PR, 1 aprobación y CI `Calidad` como regla de equipo. El plan actual de GitHub no permite branch protection técnica en repos privados; al pasar a Pro o hacer el repo público, activarla.
- **Ramas:** `feat/...`, `fix/...`, `docs/...`, `refactor/...`, `test/...`, `chore/...`.
- **Integración:** Pull Request con la plantilla, revisión de otro integrante y CI verde.
- **Merge:** squash only; la rama se elimina automáticamente y con `make pr-merge PR=...`.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/).
- **Identidad:** se resuelve con `includeIf` para la carpeta de proyectos personales;
  la configuración local no se versiona.

## 8. Flujo diario

```bash
git switch main
git pull --prune
git switch -c feat/mi-cambio

make check
make audit
make commands

git add -A
git commit -m "tipo: mensaje descriptivo"
git push -u origin feat/mi-cambio

gh pr create --base main --fill
make pr-merge PR=<número>
```

Para una funcionalidad nueva: issue → rama corta → prueba que falla →
implementación → `make check` → PR → revisión → squash merge con borrado de rama.
Para el PDF: editar el Markdown fuente, `make pdf`, revisar páginas y confirmar
que el PDF cambió en el mismo commit. La guía operativa está en
[`docs/TRABAJO_EN_EQUIPO.md`](./docs/TRABAJO_EN_EQUIPO.md).

## 9. Decisiones técnicas

| Fecha | Decisión | Motivo |
|---|---|---|
| 2026-12-11 | UI separada en inicio, analizar, historial, detalle, email, experimentos y modelo | Evita que un solo dashboard acumule formularios, gráficos y cola; mejora la navegación y la carga mental |
| 2026-12-11 | Paginación SQLite de 12 elementos con filtros y orden persistentes | Todo el historial es navegable, no solo los 50 más recientes; el lote no pinta cientos de filas |
| 2026-12-11 | Resend para informes internos y respuestas manuales | Canal transaccional verificado en `javierhenao.com`; no se automatiza la conversación con clientes |
| 2026-12-11 | No persistir correo crudo ni cuerpo de email | Minimización de PII; solo se guarda destinatario enmascarado, estado e id del proveedor |
| 2026-12-11 | Lingua con todos los idiomas y carga perezosa | Evita aceptar alemán, ruso, japonés u otros; los marcadores de español protegen anglicismos y el RSS se mantiene contenido |
| 2026-12-11 | Tema claro/oscuro/sistema persistido en `localStorage` | Accesibilidad y preferencia del usuario; `theme.js` aplica el tema antes del render para evitar destellos |
| 2026-12-11 | Atkinson Hyperlegible 400/700 con fuentes locales | Legibilidad de baja visión y cero dependencia de CDN; el cuerpo usa Atkinson y los títulos conservan la serif editorial |
| 2026-12-11 | Cabeceras CSP/anti-clickjacking y validación de `Origin` | Defensa en profundidad para la UI local; `/docs` omite CSP por el CDN de Swagger |
| 2026-12-11 | Exportación CSV en streaming y re-redacción de PII | Evita duplicar el historial en memoria y cubre registros antiguos |
| 2026-12-12 | Radar de Relación como capa aditiva (`insights/`, router y estáticos propios) | Sirve al jefe de experiencia sin tocar inferencia, urgencia ni la tabla `analyses`; las reglas del proxy de recomendación y de alerta son explícitas y auditables |
| 2026-12-12 | Nota NPS de encuesta en tabla lateral `nps_scores` | Cruza nota declarada con emoción escrita para detectar riesgo oculto; se poda al borrar análisis y no se escribe en GET |
| 2026-12-12 | Las cifras del Radar muestran su incertidumbre: margen del índice, alerta con intervalo de Wilson y causas con prueba exacta de Fisher (n ≥ 10); el proxy se evalúa con kappa de Cohen y se contrasta con encuestas reales. | Evitar conclusiones sobre muestras pequeñas y presentar el proxy como estimación, no como NPS. |
| 2026-12-10 | Exportación CSV solo-UI con BOM UTF-8 y anti-fórmulas | Excel abre tildes y eñes; se exporta todo el historial enmascarado y se prefijan las celdas peligrosas sin cambiar el contrato v1 |
| 2026-12-10 | Estado «revisado» solo en la UI, con migración aditiva | Permite triage pendiente/revisado sin cambiar el contrato v1; `ALTER TABLE` deja los registros antiguos como pendientes |
| 2026-12-10 | Pegado de varios comentarios reutiliza la ingesta del lote | Cada línea es un comentario con id automático y las mismas validaciones, límites y enmascarado de PII que el CSV; ruta de UI, sin cambiar el contrato |
| 2026-12-10 | Gráficos del historial en SVG/CSS sin librerías ni JS obligatorio | Dona y barra legibles y accesibles, con leyenda textual y sin dependencias nuevas; el contrato no cambia |
| 2026-12-10 | Borrado del historial solo por POST con token CSRF | Evita acciones destructivas por GET y bloquea disparos desde otra página |
| 2026-12-10 | Validación de idioma con `lingua` en el servicio | Rechaza solo otros idiomas claros; cubre web, API, CSV y ambos modos |
| 2026-12-07 | `uv` como gestor único | Reproducibilidad; prohibido `pip`/`requirements.txt` |
| 2026-12-07 | Ruff + ty + pre-commit | Calidad automatizada y tipos verificables |
| 2026-12-07 | Conventional Commits | Historial legible y automatizable |
| 2026-12-07 | FastAPI + Jinja2 en vez de Streamlit | Requisito mobile-first y control de accesibilidad |
| 2026-12-08 | Contrato v1 en paquete `api/` con Pydantic/OpenAPI | La UI y los clientes dependen del contrato, no del modelo |
| 2026-12-08 | Carga única en `lifespan` y health degradado | Evita cargar pesos por request y permite 503 controlado |
| 2026-12-08 | Streamlit opcional como cliente HTTP | Demuestra desacople UI/servicio sin perder la UI mobile-first |
| 2026-12-08 | Engram + Spec Kit + GGA | Memoria, especificación y revisión verificables |
| 2026-12-13 | Repositorio privado `javier-henao/emoscope` con PRs y regla de `main` protegida | El equipo trabaja desde GitHub; squash merge y borrado automático de ramas. La protección técnica requiere GitHub Pro en repo privado |
| 2026-12-13 | `docs/TRABAJO_EN_EQUIPO.md` como guía operativa | Acceso, ramas, issues, PRs, revisión y Definition of Done en un solo lugar |
| 2026-12-08 | MLflow con 3 runs y Model Registry | Evidencia reproducible de experimentos y candidato |
| 2026-12-08 | Candidato `sensible-055` con alias `candidate` | Mejor F1 urgente; no cumple recall 0,85 y no se promueve |
| 2026-12-07 | SQLite con repositorio | Cero infraestructura en el MVP; migrable a PostgreSQL |
| 2026-12-07 | Dos modelos pysentimiento | Español, CPU y clasificación; sin generación de texto |
| 2026-12-07 | Modo `demo` determinista | CI y pruebas sin descargar ~870 MB ni consumir RAM |
| 2026-12-07 | Uso académico/no comercial | La licencia de los pesos y TASS 2020 no permite venta |
| 2026-12-07 | Sin fine-tuning en el MVP | Evita datos, cómputo y riesgos éticos no aprobados |
| 2026-12-07 | 1 punto Fibonacci = 4 h | Backlog de 50 puntos = 200 h verificables |

## 10. Riesgos y gobernanza

- **Licencia:** si el docente o la empresa exigen MIT/Apache, se cambia de modelo
  antes de implementar; no se relaja la licencia.
- **Modelo no disponible:** `/health` queda degradado y `/predict` responde 503;
  la UI muestra un aviso, no una pantalla en blanco.
- **Contrato desincronizado:** `make contract` regenera OpenAPI y `make audit`
  falla si faltan rutas.
- **Candidato MLflow no cumple recall:** sensible-055 tiene recall 0,824 < 0,85;
  se queda en alias `candidate`, no en `production`.
- **Muestra sintética:** 60 filas no representan PQRS reales; el siguiente run
  debe usar `TransformersAnalyzer` y datos etiquetados aprobados.
- **Sesgo de dominio:** los modelos se entrenaron con tuits, no con PQRS; se evalúa
  en una muestra de clientes y se reportan errores.
- **Falsos negativos urgentes:** la regla prioriza recall; siempre hay revisión humana.
- **PII:** se enmascara antes de guardar y se vuelve a redactar al exportar; no
  se suben CSV reales. Nombres sin marcador, alias y direcciones sin palabra
  clave siguen fuera de cobertura.
- **Email:** Resend procesa el mensaje; solo se envía a clientes con autorización
  y la respuesta no incluye scores internos. No hay webhooks de rebotes en el MVP.
- **Cabeceras:** `/docs` no aplica CSP porque Swagger UI usa un CDN; si se exige
  CSP estricta también allí, hay que autoalojar Swagger UI.
- **Docker:** el CI construye la imagen, pero la verificación local requiere un
  daemon Docker disponible.
- **Retención:** 90 días por defecto; borrado manual desde la UI vía POST con
  confirmación y token CSRF. No se borran archivos ni la muestra de evaluación.
- **Reproducibilidad:** commits de modelos y `uv.lock` fijados; `model_version` en
  cada análisis.
- **Auditoría:** Model Card versionada, PR con evidencia y decisión registrada aquí.

## 11. Roadmap

| Hito | Criterio |
|---|---|
| M2 | Documento de 7 capítulos, 12 tickets, Gantt/CPM y repo estándar |
| MVP local | UI, CSV, urgencia, historial y Docker con `make check` verde |
| Release candidato | 200+ pruebas, benchmark en CPU y CI verde |
| M3 | Servicio de IA, despliegue y integración |
| M4 | Monitoreo, deriva, calibración y fine-tuning opcional con datos aprobados |

## 12. Configuración local (no versionar)

Dentro de la carpeta de proyectos personales, `~/.gitconfig` puede incluir:

```ini
[includeIf "gitdir:~/Desktop/Repositorios/personal/"]
    path = ~/.gitconfig-personal
```

`~/.gitconfig-personal`:

```ini
[user]
    name = <Tu Nombre>
    email = <tu-correo>
[core]
    sshCommand = ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes
```

> Ajusta la ruta y tus datos. Nunca versiones correos, claves ni tokens.
