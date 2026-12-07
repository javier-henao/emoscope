# Cronograma y ruta crítica — EmoScope

## 1. Supuestos

- Equipo de tres personas: Javier (Product Owner/lead), Daniela (Scrum Master/UX), Jorge (ML/Data).
- Capacidad: ~11 h/semana por persona durante 6 semanas, con buffer por festivos.
- El M2 (este documento) se cierra antes del inicio de la implementación.
- El modelo se consume preentrenado; no se entrena en el MVP.
- No se usan comentarios reales en el repositorio; la evaluación usa una muestra etiquetada y anonimizada.

## 2. Sprints

| Sprint | Fechas | Objetivo | Entregable |
|---|---|---|---|
| 0 | 23 nov – 6 dic | Definición M2, Model Card y licencia | Documento M2 + este cronograma |
| 1 | 7 – 13 dic | Fundación y contrato | Repo estándar, Model Card, API base |
| 2 | 14 – 20 dic | Inferencia y urgencia | Adaptador, regla, CSV, historial |
| 3 | 21 – 27 dic | UI y Docker | UI mobile-first, Docker/CI |
| 4 | 28 dic – 3 ene | Calidad y evidencia | 200+ pruebas, benchmark, revisión |
| 5 | 4 – 10 ene | PDF y Kanban | Documento final, tablero, demo |
| 6 | 11 – 17 ene | Buffer y sustentación | Correcciones, release, presentación |

## 3. Gantt

```mermaid
gantt
    title EmoScope — plan de 6 sprints
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b
    section Fundación
    ES-01 Repo estándar          :es01, 2026-12-07, 2d
    ES-02 Model Card/licencia    :es02, after es01, 1d
    ES-04 API base               :es04, 2026-12-07, 2d
    section Inferencia
    ES-03 Adaptador              :es03, after es02, 2d
    ES-05 Urgencia               :es05, after es03, 2d
    ES-06 CSV/privacidad         :es06, after es04, 2d
    ES-07 Historial              :es07, after es04, 2d
    section UI y entrega
    ES-08 UI mobile-first        :es08, after es06, 2d
    ES-09 Pruebas 200+           :es09, 2026-12-21, 4d
    ES-10 Docker/CI              :es10, after es04, 2d
    ES-11 PDF 7 capítulos        :es11, after es09, 2d
    ES-12 Kanban/evidencias      :es12, after es10, 2d
```

## 4. Ruta crítica (CPM)

Duraciones en días ideales: **1 punto = 0,5 día**. El camino crítico es
**ES-01 → ES-02 → ES-03 → ES-05 → ES-09 → ES-11** (13 días).

| Tarea | Duración (d) | Predecesoras | ES | EF | LS | LF | Holgura | ¿Crítica? |
|---|---:|---|---:|---:|---:|---:|---:|---|
| ES-01 Repo estándar | 1,5 | — | 0,0 | 1,5 | 0,0 | 1,5 | 0,0 | Sí |
| ES-02 Model Card/licencia | 1,0 | ES-01 | 1,5 | 2,5 | 1,5 | 2,5 | 0,0 | Sí |
| ES-03 Adaptador | 2,5 | ES-02 | 2,5 | 5,0 | 2,5 | 5,0 | 0,0 | Sí |
| ES-04 API base | 2,5 | ES-01 | 1,5 | 4,0 | 2,5 | 5,0 | 1,0 | No |
| ES-05 Urgencia | 1,5 | ES-03 | 5,0 | 6,5 | 5,0 | 6,5 | 0,0 | Sí |
| ES-06 CSV | 1,5 | ES-04 | 4,0 | 5,5 | 5,0 | 6,5 | 1,0 | No |
| ES-07 Historial | 1,5 | ES-04 | 4,0 | 5,5 | 5,0 | 6,5 | 1,0 | No |
| ES-08 UI mobile-first | 2,5 | ES-04, ES-06 | 5,5 | 8,0 | 8,0 | 10,5 | 2,5 | No |
| ES-09 200+ pruebas | 4,0 | ES-03, ES-04, ES-05, ES-06, ES-07 | 6,5 | 10,5 | 6,5 | 10,5 | 0,0 | Sí |
| ES-10 Docker/CI | 2,5 | ES-04 | 4,0 | 6,5 | 9,0 | 11,5 | 5,0 | No |
| ES-11 PDF 7 capítulos | 2,5 | ES-05, ES-08, ES-09 | 10,5 | 13,0 | 10,5 | 13,0 | 0,0 | Sí |
| ES-12 Kanban/evidencias | 1,5 | ES-09, ES-10 | 10,5 | 12,0 | 11,5 | 13,0 | 1,0 | No |

**Lectura:** si ES-01, ES-02, ES-03, ES-05, ES-09 o ES-11 se atrasan un día, la entrega se
atrasa. ES-10 tiene 5 días de holgura; se puede solapar con otras tareas.

## 5. Hitos

| Hito | Fecha | Criterio |
|---|---|---|
| M2 aprobado | 6 dic 2026 | Documento de 7 capítulos + 12 tickets + repo estándar |
| API demo | 13 dic 2026 | `/api/analyze` y `/health` funcionando |
| MVP local | 20 dic 2026 | UI, CSV, urgencia e historial |
| Release candidato | 3 ene 2027 | 200+ pruebas, Docker y CI verde |
| Entrega final | 17 ene 2027 | PDF final, Kanban y demo |
