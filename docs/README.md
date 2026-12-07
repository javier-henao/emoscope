# Documentación

Documentación de EmoScope para el M2 y la implementación del MVP.

| Documento | Contenido |
|---|---|
| [`M2_EmoScope_Documento_Tecnico.pdf`](./M2_EmoScope_Documento_Tecnico.pdf) | Entrega M2: portada, índice, 7 capítulos, figuras/tablas, Gantt/CPM y referencias. |
| [`M2_EmoScope_Documento_Tecnico.docx`](./M2_EmoScope_Documento_Tecnico.docx) | Versión Word editable con índice, estilos y tablas. |
| [`M2_EmoScope_Documento_Tecnico.md`](./M2_EmoScope_Documento_Tecnico.md) | Fuente editable del PDF. |
| [`MODEL_CARD.md`](./MODEL_CARD.md) | Modelos, métricas, licencia, sesgos, hardware y versiones. |
| [`CRONOGRAMA.md`](./CRONOGRAMA.md) | Sprints, Gantt y ruta crítica (CPM). |
| [`BACKLOG_12_TICKETS.md`](./BACKLOG_12_TICKETS.md) | 12 tickets, criterios de aceptación, Fibonacci/horas y trazabilidad. |
| [`KANBAN.csv`](./KANBAN.csv) | Tablero importable (Backlog, To do, In progress, Done). |
| [`BENCHMARK.md`](./BENCHMARK.md) | Protocolo de latencia y lote; resultados pendientes de ES-03. |
| [`figures/`](./figures) | Pipeline y Gantt usados en el PDF. |

## Regenerar el PDF

```bash
make pdf
```

El PDF se construye desde el Markdown con `scripts/build_m2_pdf.py`; las figuras
se regeneran con `scripts/build_figures.py`. No se edita el PDF a mano.

La versión Word se genera con `scripts/build_m2_docx.py` (`make docx`). Word
actualiza el índice y los campos al abrir el archivo; si se regenera, hay que
guardar una vez en Word para fijar el índice.

## Reglas

- Un documento, un tema.
- Fechas en ISO (`AAAA-MM-DD`).
- Enlaza cada documento desde el README o la constitución.
- No subas datos sensibles, comentarios reales, pesos ni secretos.
- Si cambia una decisión, actualiza `CONSTITUTION.md` en el mismo commit.
