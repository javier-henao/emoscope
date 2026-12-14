# Backlog de 12 tickets — EmoScope

**Convención:** 1 punto Fibonacci = media jornada = **4 horas**. La estimación total es
**50 puntos = 200 horas**. El tablero Kanban tiene columnas Backlog, To do, In progress
(WIP máximo 2) y Done; cada ticket debe enlazar a una prueba y a una tarjeta.

| ID | Historia / ticket | Criterio de aceptación verificable | Pts / h | Responsable | Depende de | Evidencia |
|---|---|---|---|---|---|---|
| ES-01 | Estandarizar el repositorio con `jan-project-standard` | `uv sync`, `make check` y pre-commit verdes; `CONSTITUTION.md`, CI, PR template y labels presentes. | 3 / 12 | Javier | — | `tests/test_docs.py`, CI |
| ES-02 | Auditar Model Card y licencia | Ficha con datos, métricas, sesgos, hardware, versión y enlaces; aviso académico/no comercial. | 2 / 8 | Jorge | ES-01 | `docs/MODEL_CARD.md`, `tests/test_model_card.py` |
| ES-03 | Adaptador de inferencia demo/transformers | Dos modos, etiquetas correctas, carga única, scores en [0,1] y benchmark p95. | 5 / 20 | Jorge | ES-02 | `tests/test_inference.py`, `docs/BENCHMARK.md` |
| ES-04 | API y contrato web | `/health`, `/api/analyze`, `/api/batch`, `/api/stats`; validación y OpenAPI; errores claros. | 5 / 20 | Javier | ES-01 | `tests/test_api.py` |
| ES-05 | Regla de urgencia | Umbral documentado, motivo, pruebas y recall/precisión en muestra etiquetada. | 3 / 12 | Jorge | ES-03 | `tests/test_urgent.py` |
| ES-06 | Ingesta CSV | Valida `id,text`, UTF-8, duplicados, límites, 500 filas y errores; enmascara PII. | 3 / 12 | Daniela | ES-04 | `tests/test_csv_ingest.py`, `tests/test_privacy.py` |
| ES-07 | Historial SQLite | Guarda, consulta, filtra urgentes, estadísticas, retención y volumen. | 3 / 12 | Jorge | ES-04 | `tests/test_repository.py` |
| ES-08 | UI mobile-first y accesible | Formulario, resultado y lote en 320/375/768/1440; teclado, foco, contraste y etiquetas. | 5 / 20 | Daniela | ES-04, ES-06 | `tests/test_web.py`, `tests/test_api.py` |
| ES-09 | 200+ pruebas y cobertura | Al menos 200 pruebas AAA, integración de API/CSV/repositorio y `make check` verde. | 8 / 32 | Todos | ES-03…ES-08 | `pytest --collect-only`, CI |
| ES-10 | Docker y CI/CD | Dockerfile, Compose, healthcheck, volumen y build en GitHub Actions. | 5 / 20 | Javier | ES-04 | `Dockerfile`, `.github/workflows/ci.yml` |
| ES-11 | Documento técnico PDF de 7 capítulos | Portada, índice, 7 capítulos, Gantt/CPM, 12 tickets, riesgos y referencias IEEE/APA. | 5 / 20 | Daniela/Javier | ES-02, ES-08 | `docs/M2_EmoScope_Documento_Tecnico.pdf` |
| ES-12 | Kanban y evidencias de cierre | 12 tarjetas, AC, puntos/horas, enlaces, demo y revisión de otro integrante. | 3 / 12 | Daniela | ES-09, ES-10 | `docs/KANBAN.csv`, PR |

## Kanban

| Columna | Regla |
|---|---|
| Backlog | Ideas y deuda; sin responsable todavía. |
| To do | Listo para tomar; AC y estimación completos. |
| In progress | WIP máximo 2 por persona; una tarjeta a la vez. |
| Done | Cumple la Definition of Done y tiene evidencia enlazada. |

## Definition of Done

- [ ] Código implementado y tipado.
- [ ] Prueba que falla si se rompe la lógica.
- [ ] Revisión de otro integrante.
- [ ] `make check` en verde.
- [ ] Documentación/Model Card actualizadas.
- [ ] Sin secretos, datos reales ni pesos en Git.
- [ ] Enlace a la tarjeta y a la evidencia en el PR.

## Trazabilidad

| Ticket | Historia | Prueba principal |
|---|---|---|
| ES-01 | Repositorio estándar | `tests/test_docs.py` |
| ES-02 | Licencia/Model Card | `tests/test_model_card.py` |
| ES-03 | Inferencia | `tests/test_inference.py` |
| ES-04 | API | `tests/test_api.py` |
| ES-05 | Urgencia | `tests/test_urgent.py` |
| ES-06 | CSV/privacidad | `tests/test_csv_ingest.py` |
| ES-07 | Historial | `tests/test_repository.py` |
| ES-08 | UI | `tests/test_web.py` |
| ES-09 | Suite | `pytest --collect-only` |
| ES-10 | Docker/CI | `.github/workflows/ci.yml` |
| ES-11 | PDF | `docs/M2_EmoScope_Documento_Tecnico.pdf` |
| ES-12 | Kanban | `docs/KANBAN.csv` |

## Extensión posterior al M2

Fuera de los 50 puntos del M2; no altera el tablero de 12 tarjetas.

| ID | Historia / ticket | Criterio de aceptación verificable | Pts / h | Depende de | Evidencia |
|---|---|---|---|---|---|
| EXT-01 | Radar de Relación (`/relacionamiento`) | Kappa del proxy de recomendación ≥ 0,60 en la muestra etiquetada; causas solo con n ≥ 10 y Fisher p < 0,05; alerta con Wilson; supuestos rotulados; `make check` verde. | 8 / 32 | ES-04, ES-05, ES-07 | `specs/002-radar-relacion/`, `docs/experiments/nps-proxy/`, `tests/test_insights*.py` |
