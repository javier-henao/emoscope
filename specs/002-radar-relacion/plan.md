# Implementation Plan: Radar de Relación

**Spec**: [spec.md](./spec.md)

## Arquitectura

```text
analyses (SQLite, sin cambios) ──► AnalysisService.iter_export_history()
                                        │
                     ┌──────────────────┼────────────────────┐
                     ▼                  ▼                    ▼
        insights/relationship.py  insights/alerts.py  insights/nps_survey.py
        (postura, segmentos,      (pico + Wilson)     (CSV id,text,nps,
         Fisher, margen)                               tabla nps_scores)
                     └──────────────────┬────────────────────┘
                                        ▼
                         api/ui/relationship.py (router)
                                        ▼
               templates/relationship.html + static/relationship.{css,js}
```

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Módulo `insights/` independiente | Extender `service.py` | No tocar el núcleo de Daniela y Javier. |
| Tabla lateral `nps_scores` | Columna nueva en `analyses` | Sin migración del esquema existente. |
| Fisher exacto en Python puro | SciPy | Sin dependencias nuevas; n pequeño. |
| Wilson para la alerta | Umbral fijo de 15 pts | Controla falsas alarmas con pocos comentarios. |
| Margen del NPS por aproximación normal | Bootstrap | Fórmula cerrada, reproducible y explicable. |

## Riesgos

- Umbral de promotor 0,60 calibrado sobre el léxico demo: repetir el barrido con
  `--mode transformers` antes de usar el Radar con el modelo real.
- Las causas por palabras no capturan negaciones ni sinónimos.
