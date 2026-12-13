# MCP — uso y política de solo lectura

**Fecha:** 2026-12-11 · **Alcance:** revisión técnica y forense de EmoScope.

Este documento registra qué servidores MCP se usaron, para qué y con qué límites.
La regla común es **solo lectura**: no se crean repositorios, no se publican
cambios, no se despliega infraestructura y no se envían datos del proyecto a
terceros.

## 1. Servidores usados

| Servidor | Uso en esta revisión | Escrituras |
|---|---|---|
| **Context7** | Documentación actual de Lingua, FastAPI y Resend: detección de idioma, middleware, envío, dominio y errores. | Ninguna |
| **MDN** | `color-scheme`, `light-dark()`, `prefers-color-scheme` y `localStorage` para el selector de tema. | Ninguna |
| **Firecrawl** | Referencias OWASP sobre CSP, cabeceras HTTP y prevención de CSRF. | Ninguna |
| **GitHub** | Búsqueda read-only de `emoscope user:javier-henao`; confirmó 0 repositorios públicos. No se creó ni modificó nada. | Ninguna |
| **Railway** | No se usó: no hay despliegue solicitado ni autorizado. | Ninguna |
| **Hex** | No se usó: no hay reuniones ni transcripciones que consultar. | Ninguna |

## 2. Evidencia de consulta

### Context7

- Biblioteca resuelta: `/pemistahl/lingua-py`.
- Consulta: construcción con todos los idiomas, precarga de modelos y valores de
  confianza.
- Decisión derivada: usar `from_all_languages()` con carga perezosa, no
  `from_languages()` limitado a cinco idiomas.

También se consultó `/websites/fastapi_tiangolo` para middleware, cabeceras de
respuesta y límites de cuerpo. La implementación final usa un middleware HTTP
propio y mantiene el límite de subida existente.

Para email se consultó `/resend/resend-python` (envío, `reply_to`, idempotencia
y excepciones) y `/websites/resend` (SPF, DKIM, DMARC y verificación del
dominio). La implementación usa `resend.Emails.send` con `idempotency_key` y
mantiene el envío desactivado por defecto.

### MDN

- [`color-scheme`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/color-scheme)
- [`light-dark()`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color_value/light-dark)
- [`prefers-color-scheme`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-color-scheme)
- [`Window.localStorage`](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage)

Decisión derivada: tokens con `light-dark()`, `color-scheme` explícito para
`Claro`/`Oscuro` y persistencia en `localStorage` con respaldo al sistema.

### GitHub

- Búsqueda: `emoscope user:javier-henao` con `perPage=10`.
- Resultado: `total_count: 0`, `items: []`.
- Conclusión: no existe un repositorio público con ese nombre en la cuenta
  prevista; no se creó remoto ni se ejecutó `git push`.

### Firecrawl

- [OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP HTTP Security Response Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

Decisión derivada: CSP sin JavaScript inline, cabeceras `X-Content-Type-Options`,
`Referrer-Policy`, `X-Frame-Options`/`frame-ancestors`, validación de `Origin`
para formularios y token CSRF en acciones destructivas.

## 3. Límites y salvaguardas

- No se enviaron comentarios reales, bases SQLite, `.env`, pesos ni artefactos
  locales a ningún MCP.
- Las consultas fueron de documentación y referencias públicas.
- No se ejecutaron acciones de escritura en GitHub, Railway ni Hex.
- En el momento de la auditoría no había remoto. Después se publicó el repositorio
  privado `javier-henao/emoscope`; las consultas MCP siguieron siendo de solo lectura.
- Los resultados se contrastaron con las pruebas locales (`make check`,
  `make audit`) antes de declararlos corregidos.

## 4. Reproducción

Las consultas se pueden repetir desde OpenCode con los servidores configurados.
Si un servidor no está disponible, el análisis debe declararlo y continuar con
la documentación local; un fallo de MCP no se convierte en una conclusión.
