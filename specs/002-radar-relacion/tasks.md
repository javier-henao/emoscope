# Tasks: Radar de Relación

**Input**: [spec.md](./spec.md) · [plan.md](./plan.md)

## Phase 1 — Núcleo analítico

- [x] T001 `insights/relationship.py`: postura, segmentos, ciclo cerrado, tendencia, valor en riesgo.
- [x] T002 Causas con contraste, mínimo de 10 comentarios y prueba exacta de Fisher.
- [x] T003 Margen de error del índice y comparación significativa entre periodos.

## Phase 2 — Funciones PRO

- [x] T004 `insights/nps_survey.py`: CSV `id,text,nps`, tabla `nps_scores`, comparación real vs. emocional.
- [x] T005 `insights/alerts.py`: alerta de pico con intervalo de Wilson.
- [x] T006 Filtro de periodo 7/30/90/todo con comparación contra la ventana anterior.

## Phase 3 — Interfaz

- [x] T007 Router `/relacionamiento` y `/relacionamiento/encuesta` (CSRF + origen).
- [x] T008 Plantilla y estilos aislados (`rr-`), modo claro/oscuro, impresión, movimiento reducido.
- [x] T009 Rótulos de incertidumbre y supuestos ilustrativos.

## Phase 4 — Evidencia

- [x] T010 `scripts/evaluate_nps_proxy.py` y `docs/experiments/nps-proxy/`.
- [x] T011 Pruebas: `test_insights.py`, `test_insights_pro.py`, `test_proxy_evaluation.py`, `test_relationship_page.py`.
- [x] T012 Model Card, COMANDOS, CONSTITUTION y backlog actualizados.
