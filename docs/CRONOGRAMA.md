# Cronograma y ruta crítica — EmoScope

## 1. Supuestos

- Equipo de tres personas: Javier (Product Owner/lead), Daniela (Scrum Master/UX), Jorge (ML/Data).
- Ventana: **23 de noviembre – 15 de diciembre de 2026**, organizada en los mismos **6 sprints**.
- Capacidad: ~29 h/semana por persona durante 23 días (≈287 h teóricas) para cubrir las 200 h del backlog con ~87 h de buffer.
- El M2 se cierra el 15 de diciembre; definición, MVP y evidencias se ejecutan en los mismos sprints.
- El modelo se consume preentrenado; no se entrena en el MVP.
- No se usan comentarios reales en el repositorio; la evaluación usa una muestra etiquetada y anonimizada.

## 2. Sprints

| Sprint | Fechas       | Objetivo                     | Entregable                                         |
| ------ | ------------ | ---------------------------- | -------------------------------------------------- |
| 1      | 23 – 26 nov | Fundación y definición     | Repo estándar, Model Card, API base, documento M2 |
| 2      | 27 – 30 nov | Inferencia, urgencia y datos | Adaptador, regla, CSV, historial                   |
| 3      | 1 – 4 dic   | UI y contenedores            | UI mobile-first, Docker/CI                         |
| 4      | 5 – 8 dic   | Calidad y benchmark          | 200+ pruebas, benchmark, revisión                 |
| 5      | 9 – 12 dic  | Evidencia y cierre           | PDF/Word, Kanban, demo                             |
| 6      | 13 – 15 dic | Buffer y sustentación       | Correcciones, release, presentación               |

## 3. Gantt

```mermaid
gantt
    title EmoScope — plan de 6 sprints (23 nov – 15 dic)
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b
    section Fundación
    ES-01 Repo estándar          :es01, 2026-11-23, 1d
    ES-02 Model Card/licencia    :es02, after es01, 1d
    ES-04 API base               :es04, 2026-11-23, 2d
    section Inferencia
    ES-03 Adaptador              :es03, after es02, 2d
    ES-05 Urgencia               :es05, after es03, 1d
    ES-06 CSV/privacidad         :es06, after es04, 1d
    ES-07 Historial              :es07, after es04, 1d
    section UI y calidad
    ES-08 UI mobile-first        :es08, after es06, 2d
    ES-10 Docker/CI              :es10, after es04, 2d
    ES-09 Pruebas 200+           :es09, 2026-12-01, 4d
    section Evidencia
    ES-11 PDF/Word               :es11, after es09, 2d
    ES-12 Kanban/evidencias      :es12, 2026-12-09, 2d
```

## 4. Ruta crítica (CPM)

Duraciones en días ideales: **1 punto = 0,5 día**. El camino crítico es
**ES-01 → ES-02 → ES-03 → ES-05 → ES-09 → ES-11** (13 días).

| Tarea                     | Duración (d) | Predecesoras                      |   ES |   EF |   LS |   LF | Holgura | ¿Crítica? |
| ------------------------- | ------------: | --------------------------------- | ---: | ---: | ---: | ---: | ------: | ----------- |
| ES-01 Repo estándar      |           1,5 | —                                |  0,0 |  1,5 |  0,0 |  1,5 |     0,0 | Sí         |
| ES-02 Model Card/licencia |           1,0 | ES-01                             |  1,5 |  2,5 |  1,5 |  2,5 |     0,0 | Sí         |
| ES-03 Adaptador           |           2,5 | ES-02                             |  2,5 |  5,0 |  2,5 |  5,0 |     0,0 | Sí         |
| ES-04 API base            |           2,5 | ES-01                             |  1,5 |  4,0 |  2,5 |  5,0 |     1,0 | No          |
| ES-05 Urgencia            |           1,5 | ES-03                             |  5,0 |  6,5 |  5,0 |  6,5 |     0,0 | Sí         |
| ES-06 CSV                 |           1,5 | ES-04                             |  4,0 |  5,5 |  5,0 |  6,5 |     1,0 | No          |
| ES-07 Historial           |           1,5 | ES-04                             |  4,0 |  5,5 |  5,0 |  6,5 |     1,0 | No          |
| ES-08 UI mobile-first     |           2,5 | ES-04, ES-06                      |  5,5 |  8,0 |  8,0 | 10,5 |     2,5 | No          |
| ES-09 200+ pruebas        |           4,0 | ES-03, ES-04, ES-05, ES-06, ES-07 |  6,5 | 10,5 |  6,5 | 10,5 |     0,0 | Sí         |
| ES-10 Docker/CI           |           2,5 | ES-04                             |  4,0 |  6,5 |  9,0 | 11,5 |     5,0 | No          |
| ES-11 PDF/Word            |           2,5 | ES-05, ES-08, ES-09               | 10,5 | 13,0 | 10,5 | 13,0 |     0,0 | Sí         |
| ES-12 Kanban/evidencias   |           1,5 | ES-09, ES-10                      | 10,5 | 12,0 | 11,5 | 13,0 |     1,0 | No          |

**Lectura:** con inicio el 23 de noviembre, la ruta crítica de 13 días cierra
alrededor del 6 de diciembre; el rango hasta el 15 de diciembre absorbe
revisión, benchmark, correcciones y buffer. Si ES-01, ES-02, ES-03, ES-05,
ES-09 o ES-11 se atrasan un día, la entrega se atrasa. ES-10 tiene 5 días de
holgura y puede solaparse.

## 5. Hitos

| Hito              | Fecha       | Criterio                                                |
| ----------------- | ----------- | ------------------------------------------------------- |
| M2 definido       | 26 nov 2026 | Documento de 7 capítulos + 12 tickets + repo estándar |
| API demo          | 30 nov 2026 | `/api/analyze` y `/health` funcionando              |
| MVP local         | 4 dic 2026  | UI, CSV, urgencia e historial                           |
| Release candidato | 8 dic 2026  | 200+ pruebas, Docker y CI verde                         |
| Entrega final M2  | 15 dic 2026 | PDF, Word, Kanban y demo                                |
