# Email transaccional con Resend

**Fecha:** 2026-12-11 · **Dominio:** `javierhenao.com` · **Remitente:** `EmoScope <no-reply@javierhenao.com>` · **Reply-to:** `soporte@javierhenao.com`

EmoScope puede enviar dos tipos de correo, siempre desde una acción manual del
agente:

1. **Informe interno:** análisis enmascarado, sentimiento, emoción, urgencia,
   motivo y enlace al detalle.
2. **Respuesta al cliente:** mensaje redactado por el agente, sin puntuaciones
   internas, sin etiquetas de urgencia y sin enlace al dashboard.

No hay envío automático, campañas ni correos masivos.

## 1. Arquitectura

```text
UI /analisis/{id}/email
  → POST con CSRF + Origin + idempotencia
  → EmailService
  → ResendEmailSender
  → Resend
  → email_deliveries (solo metadatos enmascarados)
```

Archivos:

- `src/emoscope/emailer.py`: validación, render, rate limit, idempotencia y adaptador Resend.
- `src/emoscope/repository.py`: tabla `email_deliveries` y conteo por hora.
- `src/emoscope/api/ui/router.py`: formulario y rutas de la UI.
- `templates/email_compose.html`: composición y vista previa.
- `scripts/check_email.py`: diagnóstico sin enviar correos.

## 2. Configuración

Copia `.env.example` a `.env` y completa:

```env
EMOSCOPE_EMAIL_ENABLED=true
EMOSCOPE_RESEND_API_KEY=re_...
EMOSCOPE_EMAIL_FROM="EmoScope <no-reply@javierhenao.com>"
EMOSCOPE_EMAIL_REPLY_TO="soporte@javierhenao.com"
EMOSCOPE_EMAIL_HOURLY_LIMIT=20
EMOSCOPE_EMAIL_RETENTION_DAYS=30
EMOSCOPE_PUBLIC_BASE_URL=https://emoscope.javierhenao.com
```

`.env` está ignorado por Git. **No pegues la API key en `.env.example`, en el
chat, en un issue ni en un commit.** `.env.example` es una plantilla versionada y
debe seguir vacía. Una key con permiso **Sending access** es suficiente para
enviar; `make email-check` la acepta aunque no pueda listar dominios.

`tests/test_secrets.py` recorre los archivos versionados y falla si encuentra un
token con forma de API key de Resend.

Si `EMOSCOPE_EMAIL_ENABLED` es `false` o falta la API key, la UI muestra “Email
no configurado” y los POST de email responden `503` sin enviar nada.

## 3. Verificación del dominio

En Resend, el dominio `javierhenao.com` debe estar **verified**. Los registros
DNS habituales son:

- SPF (`send.javierhenao.com` o el nombre que indique Resend).
- DKIM (`resend._domainkey.javierhenao.com`).
- DMARC (`_dmarc.javierhenao.com`), empezando con `p=none` y endureciendo
  cuando la entrega sea estable.

Comprobación local:

```bash
make email-check
```

El comando:

- no envía correos;
- muestra si el email está habilitado;
- intenta consultar los dominios de la cuenta;
- si la API key es de **solo envío**, no puede listar dominios: avisa y no falla;
- si puede listar y el dominio no aparece o no está `verified`, devuelve error;
- no imprime la API key.

Si no hay configuración, termina con código `0` y explica qué falta.

## 4. Flujo de uso

1. Abre un análisis en `/analisis/{id}`.
2. Elige **Enviar informe interno** o **Responder al cliente**.
3. Completa destinatario, asunto y mensaje.
4. En respuestas al cliente, marca el consentimiento.
5. Confirma. La UI vuelve al detalle con el mensaje “Correo enviado”.

La tabla de entregas del detalle muestra fecha, tipo, destinatario enmascarado,
estado e id del proveedor o código de error.

## 5. Privacidad

- No se guarda la dirección completa ni el cuerpo del mensaje.
- Solo se persiste `recipient_masked` (`p***a@dominio.com`), tipo, estado, id de
  Resend, error y fecha.
- El texto del análisis ya está enmascarado antes de llegar al email.
- La respuesta al cliente no incluye scores, urgencia ni enlace interno.
- No se adjuntan CSV ni archivos.
- No se usan píxeles de seguimiento.
- El rate limit por hora reduce abuso y envíos accidentales.
- La idempotencia evita duplicados por doble clic.

Resend procesa el contenido del correo como proveedor de entrega. No envíes
datos personales que no tengas autorización para tratar.

## 6. Errores

| Situación | Respuesta UI |
|---|---|
| Email desactivado o sin API key | `503` con instrucciones |
| Destinatario inválido | `400` |
| Respuesta sin consentimiento | `400` |
| Límite por hora alcanzado | `429` |
| Resend rechaza o falla | `502` |
| Token CSRF inválido | `403` |
| Análisis inexistente | `404` |

## 7. Pruebas

Las pruebas usan un `FakeSender`; nunca llaman a Resend:

```bash
uv run pytest tests/test_email.py -q
```

Cubren envío, enmascarado, validación, consentimiento, rate limit, idempotencia,
fallo del proveedor y rutas de la UI.

## 8. Límites y siguientes pasos

- No hay recepción de respuestas ni webhooks de rebotes/quejas.
- No hay envío masivo ni campañas.
- No se promete entrega; Resend y el proveedor del destinatario pueden filtrar.
- Para producción, configura `EMOSCOPE_PUBLIC_BASE_URL` con HTTPS y revisa la
  retención de `email_deliveries`.
- Si se necesita reintento automático, se debe añadir una cola y una política de
  reintentos; el MVP prefiere la acción humana.
