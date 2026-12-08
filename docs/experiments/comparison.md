# Comparación de runs — EmoScope

| run | urgent_recall | urgent_precision | urgent_f1 | sentiment_macro_f1 | emotion_macro_f1 | latency_p95_ms |
|---|---|---|---|---|---|---|
| baseline-070 | 0.2941 | 1.0 | 0.4545 | 0.9497 | 0.9107 | 0.01 |
| sensible-055 | 0.8235 | 0.8235 | 0.8235 | 0.9497 | 0.9107 | 0.008 |
| conservadora-085 | 0.0 | 0.0 | 0.0 | 0.9497 | 0.9107 | 0.009 |

**Candidato:** `sensible-055`

Se elige sensible-055 con umbrales 0.55/0.55: recall urgente 0.824, precisión 0.824, F1 urgente 0.824, p95 0.01 ms. No alcanza el recall objetivo 0,85; se documenta como limitación.
