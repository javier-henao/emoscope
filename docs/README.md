# Documentación

Documentación de EmoScope para el M2 y la implementación del MVP.

| Documento | Contenido |
|---|---|
| [`M2_EmoScope_Documento_Tecnico.pdf`](./M2_EmoScope_Documento_Tecnico.pdf) | Entrega M2: portada, índice, 7 capítulos, figuras/tablas, Gantt/CPM y referencias. |
| [`M2_EmoScope_Documento_Tecnico.docx`](./M2_EmoScope_Documento_Tecnico.docx) | Versión Word editable con portada institucional UAO, índice, estilos y tablas. |
| [`M2_EmoScope_Documento_Tecnico.md`](./M2_EmoScope_Documento_Tecnico.md) | Fuente editable del PDF. |
| [`INFORME_FINAL_EMOSCOPE.docx`](./INFORME_FINAL_EMOSCOPE.docx) | Informe final del proyecto en Word con branding UAO, capturas, Hugging Face, pruebas y anexos. |
| [`INFORME_FINAL_EMOSCOPE.md`](./INFORME_FINAL_EMOSCOPE.md) | Fuente editable del informe final. |
| [`MODEL_CARD.md`](./MODEL_CARD.md) | Modelos, métricas, licencia, sesgos, hardware y versiones. |
| [`CRONOGRAMA.md`](./CRONOGRAMA.md) | Sprints, Gantt y ruta crítica (CPM). |
| [`BACKLOG_12_TICKETS.md`](./BACKLOG_12_TICKETS.md) | 12 tickets, criterios de aceptación, Fibonacci/horas y trazabilidad. |
| [`KANBAN.csv`](./KANBAN.csv) | Tablero importable (Backlog, To do, In progress, Done). |
| [`BENCHMARK.md`](./BENCHMARK.md) | Protocolo de latencia y lote; resultados pendientes de ES-03. |
| [`../RUNBOOK.md`](../RUNBOOK.md) | Despliegue en Droplet, rollback, logs y operación (Módulo 4). |
| [`../MODEL_CARD.md`](../MODEL_CARD.md) | Copia del Model Card en la raíz para el checklist de despliegue. |
| [`COMANDOS.md`](./COMANDOS.md) | Comandos vivos; se actualiza en cada cambio. |
| [`TRABAJO_EN_EQUIPO.md`](./TRABAJO_EN_EQUIPO.md) | Acceso, ramas, PRs, revisión y nuevas implementaciones. |
| [`REPASO_SUSTENTACION.md`](./REPASO_SUSTENTACION.md) | Guía de repaso para la sustentación: arquitectura, servicios, demo y respuestas. |
| [`EMAIL.md`](./EMAIL.md) | Resend, DNS, privacidad, límites y diagnóstico de email. |
| [`CONTRATO_API.md`](./CONTRATO_API.md) | Contrato HTTP v1, errores, ejemplos y arquitectura. |
| [`openapi.json`](./openapi.json) | Esquema OpenAPI generado con `make contract`. |
| [`AUDITORIA.md`](./AUDITORIA.md) | Auditoría del estándar, contrato, UI y herramientas. |
| [`AUDITORIA_FORENSE.md`](./AUDITORIA_FORENSE.md) | Hallazgos de seguridad, trazabilidad, evidencia y correcciones. |
| [`MCP.md`](./MCP.md) | Servidores MCP usados, propósito y política de solo lectura. |
| [`HERRAMIENTAS.md`](./HERRAMIENTAS.md) | Engram, Spec Kit, Guardian Angel y Gentle-AI. |
| [`MLFLOW.md`](./MLFLOW.md) | MLflow, 3 runs, subgrupos y Model Registry. |
| [`experiments/`](./experiments) | Comparación CSV/Markdown/PNG y métricas de los runs. |
| [`experiments/nps-proxy/`](./experiments/nps-proxy) | Evidencia del proxy de recomendación y sus límites. |
| [`figures/`](./figures) | Pipeline, Gantt, banner UAO y portada institucional usados en el PDF/Word. |

## Regenerar el PDF

```bash
make pdf
```

El PDF se construye desde el Markdown con `scripts/build_m2_pdf.py`; las figuras
se regeneran con `scripts/build_figures.py`. No se edita el PDF a mano.

La versión Word se genera con `scripts/build_m2_docx.py` (`make docx`). Word
actualiza el índice y los campos al abrir el archivo; si se regenera, hay que
guardar una vez en Word para fijar el índice.

La portada institucional UAO se genera con `scripts/build_uao_cover.py`
(`make uao-cover`) a partir de `figures/uao_banner.png`. Usa la paleta oficial
(vino `#8A1428`, rojo `#FF051E`, crema `#FBF5EC`) y el logo UAO.

## Reglas

- Un documento, un tema.
- Fechas en ISO (`AAAA-MM-DD`).
- Enlaza cada documento desde el README o la constitución.
- No subas datos sensibles, comentarios reales, pesos ni secretos.
- Si cambia una decisión, actualiza `CONSTITUTION.md` en el mismo commit.
