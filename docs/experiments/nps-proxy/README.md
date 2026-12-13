# Evaluación del proxy de recomendación (Radar de Relación)

- Datos: `data/evaluation/comments_labeled.csv` (60 comentarios sintéticos).
- Modelo: `demo-lexicon-0.1`.
- Umbral de promotor evaluado: 0.60.
- Referencia: postura calculada con las etiquetas humanas (confianza 1).

## Resultado

| Métrica | Valor |
|---|---:|
| Exactitud | 0.967 |
| Kappa de Cohen | 0.950 |
| Macro F1 | 0.967 |
| Índice con etiquetas humanas | +0 |
| Índice con predicciones | +3 |
| Sesgo del índice | +3 pts |

Objetivo: kappa ≥ 0.60 (acuerdo sustancial, Landis y Koch, 1977). Con este modelo el proxy cumple el objetivo.

## Matriz de confusión (filas: etiquetas humanas; columnas: predicción)

| | Promotor | Pasivo | Detractor |
|---|---:|---:|---:|
| Promotor | 20 | 0 | 0 |
| Pasivo | 0 | 20 | 0 |
| Detractor | 0 | 2 | 18 |

## Barrido del umbral de promotor

| Umbral | Exactitud | Kappa | Macro F1 | Índice predicho | Sesgo |
|---:|---:|---:|---:|---:|---:|
| 0.50 | 0.967 | 0.950 | 0.967 | +3 | +3 |
| 0.55 | 0.967 | 0.950 | 0.967 | +3 | +3 |
| 0.60 | 0.967 | 0.950 | 0.967 | +3 | +3 |
| 0.65 | 0.767 | 0.650 | 0.753 | -17 | -17 |
| 0.70 | 0.633 | 0.450 | 0.531 | -30 | -30 |
| 0.75 | 0.633 | 0.450 | 0.531 | -30 | -30 |
| 0.80 | 0.633 | 0.450 | 0.531 | -30 | -30 |
| 0.85 | 0.633 | 0.450 | 0.531 | -30 | -30 |
| 0.90 | 0.633 | 0.450 | 0.531 | -30 | -30 |

## Lectura crítica

- Esto mide **fidelidad** del proxy a las etiquetas, no **validez externa**: no
  prueba que el proxy coincida con la nota 0-10 de un cliente real.
- El kappa alto está inflado: la muestra sintética se escribió con el mismo
  vocabulario que reconoce el léxico demo (F1 de sentimiento 0,95). Es un piso
  de verificación del pipeline, no una medida de calidad en producción.
- La muestra es sintética y pequeña; el léxico demo concentra la confianza
  positiva en 0,62-0,69, por eso umbrales ≥ 0,70 colapsan los promotores.
  Con RoBERTuito (`--mode transformers`) el barrido debe repetirse.
- Validación externa: `scripts/validate_nps_survey.py` compara el proxy con
  la nota de una encuesta `id,text,nps` (brecha con IC 95 %, kappa y matriz)
  y deja un informe `survey-<ola>.md` por ola en esta carpeta.
