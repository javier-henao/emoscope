"""Envío de informes y respuestas por email mediante Resend.

La dirección del destinatario y el cuerpo del mensaje no se persisten: solo se
guarda un resumen enmascarado para auditoría. El envío es siempre una acción
humana de la UI y se desactiva por defecto en pruebas y CI.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import quote

from email_validator import EmailNotValidError, validate_email

from emoscope.config import Settings
from emoscope.domain import Analysis
from emoscope.repository import AnalysisRepository, EmailDelivery

EMAIL_KINDS = {"report", "reply"}
EMAIL_SUBJECT_MAX = 120
EMAIL_MESSAGE_MAX = 5000


class EmailError(Exception):
    """Error base de la capa de email."""


class EmailNotConfigured(EmailError):
    """El envío real no está habilitado o falta la API key."""


class EmailValidationError(EmailError):
    """El destinatario, asunto o mensaje no son válidos."""


class EmailRateLimited(EmailError):
    """Se superó el límite de envíos por hora."""


class EmailProviderError(EmailError):
    """Resend rechazó o no pudo completar el envío."""


@dataclass(frozen=True)
class OutgoingEmail:
    """Mensaje listo para entregar al proveedor."""

    recipient: str
    subject: str
    html: str
    text: str
    kind: str
    idempotency_key: str


class EmailSender(Protocol):
    """Puerto de salida para poder probar sin llamar a Resend."""

    def send(self, email: OutgoingEmail) -> str:
        """Envía el mensaje y devuelve el identificador del proveedor."""


class NullEmailSender:
    """Implementación usada cuando el correo real está desactivado."""

    def send(self, email: OutgoingEmail) -> str:
        raise EmailNotConfigured("El envío de email no está configurado.")


class ResendEmailSender:
    """Adaptador mínimo del SDK oficial de Resend."""

    def __init__(self, *, api_key: str, from_address: str, reply_to: str):
        self.api_key = api_key
        self.from_address = from_address
        self.reply_to = reply_to

    def send(self, email: OutgoingEmail) -> str:
        import resend
        import resend.exceptions

        resend.api_key = self.api_key
        params: resend.Emails.SendParams = {
            "from": self.from_address,
            "to": [email.recipient],
            "subject": email.subject,
            "html": email.html,
            "text": email.text,
            "reply_to": [self.reply_to],
            "tags": [{"name": "kind", "value": email.kind}],
        }
        try:
            response = resend.Emails.send(
                params,
                options={"idempotency_key": email.idempotency_key},
            )
        except resend.exceptions.ValidationError as exc:
            raise EmailValidationError(str(exc)) from exc
        except resend.exceptions.RateLimitError as exc:
            raise EmailRateLimited(str(exc)) from exc
        except resend.exceptions.ResendError as exc:
            raise EmailProviderError(str(exc)) from exc
        except ValueError as exc:
            raise EmailValidationError(str(exc)) from exc
        return str(response["id"])


def mask_email(address: str) -> str:
    """Enmascara el buzón para guardar solo evidencia no reversible."""
    local, _, domain = address.partition("@")
    if not domain:
        return "***"
    masked_local = f"{local[:1]}***" if len(local) <= 2 else f"{local[0]}***{local[-1]}"
    return f"{masked_local}@{domain}"


def normalize_recipient(value: str) -> str:
    """Valida y normaliza una dirección sin consultar DNS."""
    try:
        return validate_email(value, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise EmailValidationError("El correo del destinatario no es válido.") from exc


def _paragraphs(message: str) -> str:
    """Convierte texto plano en párrafos HTML seguros."""
    blocks = [block.strip() for block in re.split(r"\n\s*\n", message) if block.strip()]
    return "".join(f"<p>{html.escape(block).replace(chr(10), '<br>')}</p>" for block in blocks)


def _layout(*, title: str, body: str, footer: str) -> str:
    return (
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title></head>"
        '<body style="margin:0;background:#f2ece1;color:#1b1712;'
        'font-family:Arial,Helvetica,sans-serif;line-height:1.6">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="background:#f2ece1;padding:24px 12px">'
        '<tr><td align="center">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:640px;background:#fffaf2;border:1px solid #d9cdbd;'
        'border-radius:18px;overflow:hidden">'
        '<tr><td style="background:#6b1a2a;color:#fff8ef;padding:20px 24px">'
        '<strong style="font-size:20px">EmoScope</strong>'
        '<div style="font-size:12px;opacity:.85">Mesa de triage</div>'
        "</td></tr>"
        f'<tr><td style="padding:24px">{body}</td></tr>'
        '<tr><td style="padding:16px 24px;border-top:1px solid #d9cdbd;'
        'color:#62574b;font-size:12px">'
        f"{footer}"
        "</td></tr></table></td></tr></table></body></html>"
    )


def render_report(
    analysis: Analysis,
    *,
    base_url: str,
    message: str = "",
) -> tuple[str, str, str]:
    """Devuelve asunto, texto y HTML del informe interno."""
    subject = f"EmoScope · Informe del análisis #{analysis.id}"
    link = f"{base_url}/analisis/{quote(analysis.id, safe='')}"
    intro = message.strip() or "Se registró un análisis que requiere revisión humana."
    text = (
        f"{intro}\n\n"
        f"ID: {analysis.id}\n"
        f"Texto: {analysis.text}\n"
        f"Sentimiento: {analysis.sentiment_label} ({analysis.sentiment_percent}%)\n"
        f"Emoción: {analysis.emotion_label} ({analysis.emotion_percent}%)\n"
        f"Urgente: {'Sí' if analysis.urgent else 'No'}\n"
        f"Motivo: {analysis.urgency_reason}\n"
        f"Modelo: {analysis.model_version}\n\n"
        f"Ver detalle: {link}\n"
    )
    body = (
        '<h1 style="font-size:22px;margin:0 0 12px">Informe de análisis</h1>'
        f"<p>{html.escape(intro)}</p>"
        '<table role="presentation" width="100%" cellpadding="6" cellspacing="0" '
        'style="border-collapse:collapse;font-size:14px">'
        f"<tr><td><strong>ID</strong></td><td>{html.escape(analysis.id)}</td></tr>"
        f"<tr><td><strong>Sentimiento</strong></td><td>{analysis.sentiment_label} "
        f"({analysis.sentiment_percent}%)</td></tr>"
        f"<tr><td><strong>Emoción</strong></td><td>{analysis.emotion_label} "
        f"({analysis.emotion_percent}%)</td></tr>"
        f"<tr><td><strong>Urgente</strong></td><td>{'Sí' if analysis.urgent else 'No'}</td></tr>"
        f"<tr><td><strong>Motivo</strong></td><td>{html.escape(analysis.urgency_reason)}</td></tr>"
        "</table>"
        '<blockquote style="margin:16px 0;padding:12px 16px;border-left:4px solid #b8471f;'
        'background:#f8f1e7">'
        f"{html.escape(analysis.text)}</blockquote>"
        f'<p><a href="{html.escape(link)}" style="color:#6b1a2a">Abrir en EmoScope</a></p>'
    )
    footer = "Informe interno generado por EmoScope. No responder a este mensaje."
    return subject, text, _layout(title=subject, body=body, footer=footer)


def render_reply(
    analysis: Analysis,
    *,
    base_url: str,
    message: str,
) -> tuple[str, str, str]:
    """Devuelve asunto, texto y HTML de una respuesta al cliente."""
    subject = f"Respuesta a tu comentario #{analysis.id}"
    text = f"{message}\n\nReferencia: {analysis.id}\nEste mensaje fue enviado desde EmoScope.\n"
    body = (
        '<h1 style="font-size:22px;margin:0 0 12px">Respuesta a tu comentario</h1>'
        f"{_paragraphs(message)}"
        '<p style="margin-top:20px;color:#62574b;font-size:13px">'
        f"Referencia: <strong>{html.escape(analysis.id)}</strong></p>"
    )
    footer = (
        "Enviado por EmoScope. Si necesitas ayuda, responde a este correo y "
        "te atenderemos desde soporte@javierhenao.com."
    )
    return subject, text, _layout(title=subject, body=body, footer=footer)


class EmailService:
    """Orquesta validación, límite, idempotencia, render y registro."""

    def __init__(
        self,
        *,
        sender: EmailSender,
        repository: AnalysisRepository,
        settings: Settings,
    ):
        self.sender = sender
        self.repository = repository
        self.settings = settings

    @property
    def configured(self) -> bool:
        return self.settings.email_configured

    def send(
        self,
        *,
        analysis: Analysis,
        kind: str,
        recipient: str,
        subject: str,
        message: str,
        idempotency_key: str,
    ) -> EmailDelivery:
        if not self.configured:
            raise EmailNotConfigured("El envío de email no está configurado.")
        if kind not in EMAIL_KINDS:
            raise EmailValidationError("El tipo de email no es válido.")
        if not idempotency_key or len(idempotency_key) > 64:
            raise EmailValidationError("La clave de envío no es válida.")
        existing = self.repository.get_email_delivery(idempotency_key)
        if existing is not None:
            if existing.status == "sent":
                return existing
            raise EmailProviderError("El envío anterior falló; inténtalo de nuevo.")
        if self._rate_limited():
            raise EmailRateLimited("Se alcanzó el límite de envíos por hora.")
        normalized = normalize_recipient(recipient)
        cleaned_subject = " ".join(subject.splitlines()).strip()[:EMAIL_SUBJECT_MAX]
        cleaned_message = message.strip()
        if len(cleaned_message) > EMAIL_MESSAGE_MAX:
            raise EmailValidationError(f"El mensaje supera {EMAIL_MESSAGE_MAX} caracteres.")
        if kind == "reply" and not cleaned_message:
            raise EmailValidationError("La respuesta no puede estar vacía.")

        if kind == "report":
            default_subject, text, html_body = render_report(
                analysis,
                base_url=self.settings.public_base_url,
                message=cleaned_message,
            )
        else:
            default_subject, text, html_body = render_reply(
                analysis,
                base_url=self.settings.public_base_url,
                message=cleaned_message,
            )
        outgoing = OutgoingEmail(
            recipient=normalized,
            subject=cleaned_subject or default_subject,
            html=html_body,
            text=text,
            kind=kind,
            idempotency_key=idempotency_key,
        )
        try:
            provider_id = self.sender.send(outgoing)
        except EmailProviderError as exc:
            self.repository.save_email_delivery(
                delivery_id=idempotency_key,
                analysis_id=analysis.id,
                kind=kind,
                recipient_masked=mask_email(normalized),
                status="failed",
                provider_id=None,
                error_code=type(exc).__name__,
            )
            raise
        except EmailRateLimited:
            raise
        except EmailError:
            raise
        except Exception as exc:  # pragma: no cover - frontera con el SDK
            self.repository.save_email_delivery(
                delivery_id=idempotency_key,
                analysis_id=analysis.id,
                kind=kind,
                recipient_masked=mask_email(normalized),
                status="failed",
                provider_id=None,
                error_code="EmailProviderError",
            )
            raise EmailProviderError("No se pudo enviar el correo.") from exc
        return self.repository.save_email_delivery(
            delivery_id=idempotency_key,
            analysis_id=analysis.id,
            kind=kind,
            recipient_masked=mask_email(normalized),
            status="sent",
            provider_id=provider_id,
            error_code=None,
        )

    def _rate_limited(self) -> bool:
        since = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        return (
            self.repository.count_email_deliveries_since(since) >= self.settings.email_hourly_limit
        )
