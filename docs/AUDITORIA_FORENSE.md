# Auditoría forense — seguridad, trazabilidad y evidencia

**Fecha:** 2026-12-11 · **Alcance:** API FastAPI, UI Jinja, frontend Streamlit,
contrato OpenAPI, persistencia SQLite, exportación CSV, dependencias y cadena de
suministro local. **Modo:** solo lectura sobre servicios externos; sin despliegue.
La auditoría se realizó antes de publicar el repositorio privado; la publicación
posterior no cambia los hallazgos, pero el remoto ya existe.

> "Forense" se interpreta aquí como **auditoría de seguridad, trazabilidad y
> evidencia reproducible**, no como análisis médico-legal.

## 1. Resumen ejecutivo

| Severidad | Hallazgos | Estado |
|---|---:|---|
| Alta | Detección de idioma incompleta; cabeceras de seguridad ausentes; PII en exportación de registros antiguos | Corregidos |
| Media | CRLF en el contrato; conteos de pruebas desincronizados; permisos de scripts `.specify`; exportación en memoria | Corregidos |
| Baja | CSRF solo en acciones destructivas; CSP de Swagger; peso de Lingua; Docker no verificable localmente | Mitigados o documentados |

Resultado de la verificación final: **734 pruebas en verde**, `ruff check` y
`ty check` sin hallazgos, `make commands` en verde y `git diff --check` limpio.

## 2. Metodología

1. Inventario del árbol de trabajo y del estado de Git.
2. Revisión estática de rutas, contratos, middleware, privacidad, repositorio,
   exportación y plantillas.
3. Pruebas dinámicas con `TestClient`: cabeceras, CSP, CSRF, origen cruzado,
   exportación y detección de idioma.
4. Contraste con documentación actual mediante **Context7**, **MDN** y
   **Firecrawl** (ver [`MCP.md`](./MCP.md)). **GitHub** se consultó en modo
   read-only y confirmó 0 repositorios públicos para la cuenta prevista.
5. Corrección y prueba de regresión por cada hallazgo.
6. Regeneración del contrato y de los documentos M2.

## 3. Hallazgos y correcciones

### F-01 — La detección de idioma aceptaba idiomas fuera del español

**Severidad:** alta.

**Evidencia:** el detector se construía con cinco idiomas (español, inglés,
portugués, francés e italiano). Textos claros en alemán, neerlandés, ruso,
japonés, chino, coreano, árabe, griego, sueco, turco y polaco se aceptaban como
español. El contrato promete rechazar comentarios que no estén en español.

**Corrección:**

- `LanguageDetectorBuilder.from_all_languages()` con carga perezosa.
- Umbral de confianza `0.35` y margen `0.25` sobre el español.
- Señales léxicas inequívocas de español para no rechazar textos con anglicismos
  («El delivery fue terrible») ni textos cortos ambiguos.
- Pruebas nuevas para los idiomas anteriores y para español informal.

**Resultado:** los textos extranjeros claros se rechazan; los comentarios
españoles con préstamos se aceptan.

**Límite residual:** un texto muy corto y ambiguo («Hello», «Thanks») puede
aceptarse por diseño conservador. La validación no sustituye la revisión humana.

### F-02 — Faltaban cabeceras de seguridad y caché

**Severidad:** alta.

**Evidencia:** las respuestas no incluían CSP, `X-Content-Type-Options`,
`X-Frame-Options`, `Referrer-Policy` ni `Permissions-Policy`. Las páginas con
historial no declaraban `Cache-Control: no-store`.

**Corrección:**

- Middleware `security_headers` en `src/emoscope/api/app.py`.
- CSP: `default-src 'self'`, `script-src 'self'`, `frame-ancestors 'none'`,
  `form-action 'self'`, `object-src 'none'`, `base-uri 'self'`.
- `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `Permissions-Policy` restrictiva y `Cross-Origin-Opener-Policy`.
- `Cache-Control: no-store` en HTML y API.
- `/docs` y `/redoc` quedan fuera de la CSP porque Swagger UI carga recursos de
  un CDN; el resto de cabeceras sí se aplica.
- `style-src 'unsafe-inline'` se mantiene para los anchos calculados de las
  barras y la dona; no se permite JavaScript inline.

**Pruebas:** `tests/test_contract.py` verifica las cabeceras y la excepción de
Swagger.

### F-03 — Acciones de UI aceptaban POST de otro origen

**Severidad:** media-alta.

**Evidencia:** los formularios `/analyze`, `/batch` y `/paste` no validaban
`Origin`. Las acciones destructivas sí tenían token CSRF.

**Corrección:**

- Validación de `Origin` para métodos no seguros en rutas de UI.
- La API queda fuera de esta comprobación porque Streamlit la consume desde otro
  puerto y CORS ya restringe el origen.
- Se conserva el token CSRF en revisión y borrado, y cookies `HttpOnly` +
  `SameSite=Strict`.

**Pruebas:** un POST con `Origin: https://attacker.example` devuelve `403` y no
guarda nada; un POST del mismo origen se acepta.

### F-04 — PII en exportaciones de registros antiguos

**Severidad:** alta.

**Evidencia:** los registros nuevos se guardan enmascarados, pero una base creada
antes de ampliar la cobertura de nombres, direcciones y cédulas podía contener
PII y exportarse sin volver a redactar.

**Corrección:** `build_history_csv` vuelve a aplicar `redact_pii` al texto de cada
registro antes de serializarlo. Es idempotente para los registros ya enmascarados.

**Pruebas:** `tests/test_history_export.py` exporta un correo, un teléfono y una
dirección sin enmascarar y verifica `[EMAIL]`, `[TELÉFONO]` y `[DIRECCIÓN]`.

### F-05 — La exportación cargaba todo el historial en memoria

**Severidad:** media.

**Evidencia:** `list_all()` materializaba todas las filas y `build_history_csv()`
construía el CSV completo como una cadena antes de responder.

**Corrección:**

- `AnalysisRepository.iter_all()` usa un cursor SQLite.
- `EmoScopeService.iter_export_history()` expone el iterador.
- `iter_history_csv()` genera el CSV por filas y la ruta responde con
  `StreamingResponse`.
- Se conserva `build_history_csv()` para pruebas y usos pequeños.

**Pruebas:** las pruebas de exportación siguen cubriendo BOM, filtros, nombres de
archivo y anti-fórmulas; el cliente recibe el CSV completo.

### F-06 — `docs/openapi.json` tenía CRLF

**Severidad:** media.

**Evidencia:** 1.011 líneas CRLF; `git diff --check` fallaba en todas las líneas y
el diff era enorme.

**Corrección:**

- `scripts/export_openapi.py` escribe con `newline="\n"`.
- `.gitattributes` fuerza `docs/openapi.json text eol=lf`.
- `make contract` regenera el archivo y `git diff --check` queda limpio.

### F-07 — Conteos de pruebas desincronizados

**Severidad:** media para la entrega.

**Evidencia:** el árbol real tenía 536 pruebas, pero README decía 488, el
Markdown M2 377, la auditoría 406 y el PDF/Word 329.

**Corrección:** se unificó el conteo final en **734 pruebas** en README, AGENTS,
CONSTITUTION, M2, auditoría, specs y constitución de Spec Kit. El PDF y el Word
se regeneran desde el Markdown.

### F-08 — Permisos de scripts `.specify`

**Severidad:** baja.

**Evidencia:** seis scripts aparecían con cambio de modo `755 → 644`.

**Corrección:** se restauró el bit de ejecución con `chmod +x`.

### F-09 — Peso y comportamiento de Lingua

**Severidad:** baja-media.

**Evidencia:** el paquete instalado ocupa ~304 MB y el wheel ~170 MB. Con carga
perezosa de todos los idiomas, el RSS máximo observado fue ~131 MB y la primera
detección tardó ~0,4 s.

**Decisión:** se mantiene Lingua por precisión y se documenta el coste. No se
precargan todos los modelos; se cargan bajo demanda y se comparten en el proceso.
En Docker, la imagen base crece; el CI construye la imagen para detectar fallos.

### F-10 — CSRF en formularios no destructivos

**Severidad:** baja.

**Evidencia:** `/analyze` y `/batch` no llevan token CSRF.

**Mitigación:** `SameSite=Strict` en la cookie de sesión, validación de `Origin`
y CORS restringido. El riesgo residual es bajo: un atacante no puede leer la
respuesta ni borrar datos; solo podría intentar insertar un comentario desde otro
origen, y la comprobación de `Origin` lo bloquea en navegadores modernos.

### F-11 — Docker no verificable en esta máquina

**Severidad:** baja.

**Evidencia:** no hay daemon Docker disponible (`docker info` falla). El CI
construye la imagen y ejecuta un smoke test de `/health`.

**Pendiente:** ejecutar `docker build` y `docker run` en una máquina con Docker
antes de la entrega final.

### F-12 — Candidato MLflow por debajo del objetivo

**Severidad:** media (de producto, no de seguridad).

**Evidencia:** `sensible-055` tiene recall urgente 0,824 < 0,85. Está en alias
`candidate`, no en `production`.

**Decisión:** se mantiene la limitación visible en Model Card, README y M2. No se
promueve el candidato.

## 4. Evidencia de verificación

```text
pytest --collect-only  → 734 tests collected
pytest                 → 734 passed
ruff check .           → All checks passed
ty check               → All checks passed
make commands          → docs/COMANDOS.md cubre targets, scripts, extras y endpoints
git diff --check       → sin errores
```

Comprobaciones manuales:

- Alemán, neerlandés, ruso, japonés, chino, coreano, árabe, griego, sueco, turco
  y polaco → rechazados.
- «El delivery fue terrible» y «Thanks, el pedido llegó bien» → aceptados.
- `GET /` → CSP, `X-Frame-Options: DENY`, `Cache-Control: no-store`.
- `GET /docs` → sin CSP (Swagger necesita su CDN), con el resto de cabeceras.
- `POST /analyze` con `Origin` externo → `403 cross_origin`, sin persistencia.
- Exportación CSV → BOM UTF-8, anti-fórmulas, PII re-redactada y respuesta
  streaming.
- Navegador headless (1440 y 390 px): tema claro/oscuro/sistema, persistencia tras
  recarga, `scrollWidth == innerWidth` sin desbordamiento horizontal y foco
  visible.

## 5. Riesgos residuales

1. **Idioma:** textos muy cortos o ambiguos pueden aceptarse; la política es
   conservadora para no rechazar español informal.
2. **PII:** nombres sin marcador, alias, direcciones rurales sin palabra clave y
   documentos alfanuméricos siguen fuera de cobertura. La exportación re-redacta,
   pero no inventa detecciones que el redactor no soporta.
3. **Swagger:** la CSP se omite en `/docs` por los recursos del CDN. Si se
   requiere CSP estricta también allí, hay que autoalojar Swagger UI.
4. **Docker:** pendiente de verificación local; el CI es la evidencia actual.
5. **Modelo:** la muestra es sintética y el candidato no alcanza recall 0,85.
6. **CSP y estilos inline:** los anchos de barras usan atributos `style`; se
   permite `style-src 'unsafe-inline'` y se mantiene `script-src 'self'`.

## 6. Fase 2 — paginación y email (2026-12-11)

La segunda revisión separó el dashboard en páginas y añadió email transaccional.
Hallazgos y estado:

- **Historial acumulado:** la UI solo cargaba 50 registros y los filtros eran CSS.
  Corregido con `AnalysisPage`, `list_page()` y paginación SQLite de 12 elementos.
- **Lotes:** un CSV de 500 filas pintaba todas las filas. Corregido con
  POST/redirect/GET al historial paginado.
- **Detalle:** ahora existe `/analisis/{id}` con revisión y envío de email.
- **Email:** implementado con Resend, dominio `javierhenao.com`, remitente
  `no-reply@` y reply-to `soporte@`. Solo se guarda destinatario enmascarado,
  estado, id del proveedor y error; no se persiste correo crudo ni cuerpo.
- **Abuso:** rate limit por hora, idempotencia por `send_id`, CSRF, `Origin`,
  consentimiento para clientes y errores seguros.
- **Privacidad:** la respuesta al cliente no incluye scores internos ni enlace al
  dashboard; el informe interno usa el texto ya enmascarado.
- **Evidencia:** 734 pruebas en verde, incluyendo paginación, email, rate limit,
  idempotencia, rutas de la UI y la capa Radar de Relación.

Riesgo residual: no hay recepción de respuestas ni webhooks de rebotes; la API key
debe vivir en `.env` y el dominio debe seguir verificado en Resend.

## 7. Fase 3 — Radar de Relación (2026-12-13)

Se integró el parche de Jorge en la rama `feat/radar-relacion` y se corrigieron
los bloqueadores detectados en la revisión:

- El índice se presenta como **proxy de recomendación**, no como NPS oficial.
- `nps_scores` se movió al repositorio y usa la misma conexión SQLite; funciona
  con `:memory:`.
- `GET /relacionamiento` ya no escribe ni poda filas; la limpieza ocurre en los
  borrados del historial.
- Los IDs de encuesta se hashean (`nps-…`) para no persistir PII ni sobrescribir
  análisis existentes.
- El ciclo cerrado solo cuenta emails de respuesta al cliente (`reply`), no
  informes internos (`report`).
- Se probaron 734 casos, incluido historial grande, memoria, colisión de IDs y
  lectura sin escrituras.

## 8. Referencias

- OWASP. (s. f.). *Content Security Policy Cheat Sheet*. https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html
- OWASP. (s. f.). *HTTP Security Response Headers Cheat Sheet*. https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html
- OWASP. (s. f.). *Cross-Site Request Forgery Prevention Cheat Sheet*. https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- MDN Web Docs. (s. f.). *color-scheme*. https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/color-scheme
- MDN Web Docs. (s. f.). *light-dark()*. https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color_value/light-dark
- MDN Web Docs. (s. f.). *Window.localStorage*. https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage
