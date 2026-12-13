# Validación del proxy de recomendación con encuesta — ola `demo`

> El proxy **no es un NPS oficial**. Este informe mide cuánto se parece a la
> nota 0-10 que dieron los mismos clientes.

- Fuente: **sintética** (no es una encuesta real); SHA-256 `d44b3c91d54407b2…`.
- Recolección: 2026-12-12 a 2026-12-12.
- Respuestas: 24. Modelo: `demo-lexicon-0.1`. Umbral de promotor: 0.60.

## Resultado

| Métrica | Valor |
|---|---:|
| Índice con la nota de la encuesta | -8 |
| Índice del proxy (texto) | -8 |
| Brecha (encuesta - proxy) | +0.0 pts |
| IC 95 % de la brecha | -37.3 a +37.3 pts |
| Kappa de Cohen | 0.473 |
| Exactitud | 0.667 |

Objetivo: kappa ≥ 0.60. El proxy **no** alcanza el objetivo en esta ola; el Radar debe leerse como orientativo.

## Matriz de confusión (filas: nota de la encuesta; columnas: proxy)

| | Promotor | Pasivo | Detractor |
|---|---:|---:|---:|
| Promotor | 6 | 0 | 2 |
| Pasivo | 2 | 2 | 2 |
| Detractor | 2 | 0 | 8 |

## Lectura crítica

- El IC usa la aproximación normal de diferencias pareadas (nota y texto del
  mismo cliente). Si el intervalo incluye 0, la brecha no es concluyente.
- No corrige el sesgo de quien responde la encuesta ni el de quien escribe.
- Muestra pequeña (n < 30): el IC es aproximado y muy ancho.
- Datos sintéticos: verifican el cálculo, no la validez del proxy.
