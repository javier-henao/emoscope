# Benchmark del Radar de Relación

- Entorno: Python 3.13.5, SQLite 3.49.1, Windows-11.
- Datos: sintéticos, semilla 7, fechas en 120 días; mediana de 7 repeticiones tras un calentamiento.
- Reproducir: `uv run python scripts/benchmark_radar.py`.

## Página `/relacionamiento` (ms)

Columna «antes»: `main` en 4ee380e, misma máquina y semilla, corrida justo antes.

| Análisis | Todo (antes) | Todo | 30 días (antes) | 30 días |
|---:|---:|---:|---:|---:|
| 300 | 21.5 | 22.3 | 17.1 | 17.2 |
| 1000 | 100.5 | 56.1 | 39.9 | 43.2 |
| 5000 | 3903.2 | 252.3 | 265.0 | 179.1 |

## Desglose (ms)

| Análisis | Leer historial | `build_report` | `detect_spike` |
|---:|---:|---:|---:|
| 300 | 2.8 | 10.8 | 0.9 |
| 1000 | 9.9 | 35.6 | 2.6 |
| 5000 | 45.6 | 167.7 | 14.0 |

## Lectura

- El cuello de botella era la prueba exacta de Fisher de los drivers: sumaba
  combinatorias con enteros gigantes (`math.comb`) y crecía de forma explosiva.
  Ahora usa `math.lgamma` y la razón entre términos vecinos; el p-valor coincide
  hasta el redondeo de coma flotante y los drivers elegidos son los mismos
  (lo verifica `tests/test_radar_performance.py`).
- Los tiempos varían entre corridas en un portátil (±30 %); compare órdenes de
  magnitud, no décimas.
- Leer el historial desde SQLite es una fracción menor del tiempo; por eso no
  se movieron las agregaciones a SQL: el periodo «Todo» y la alerta de pico
  necesitan todo el historial y la ganancia no compensaría el riesgo de cambiar
  la semántica (días locales, zonas horarias).
- Límite práctico: la página es interactiva hasta unos miles de análisis.
  Si el historial crece a decenas de miles, el siguiente paso es agregar por día
  en SQL y cachear los drivers; se recomienda repetir este benchmark antes.
