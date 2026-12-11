from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from emoscope.api import create_app
from emoscope.config import Settings
from emoscope.emailer import (
    EmailNotConfigured,
    EmailProviderError,
    EmailRateLimited,
    EmailService,
    EmailValidationError,
    OutgoingEmail,
    render_reply,
    render_report,
)
from emoscope.inference import DemoAnalyzer


class FakeSender:
    def __init__(self, *, fail: bool = False):
        self.fail = fail
        self.sent: list[OutgoingEmail] = []

    def send(self, email: OutgoingEmail) -> str:
        if self.fail:
            raise EmailProviderError("fallo simulado")
        self.sent.append(email)
        return f"provider-{len(self.sent)}"


def _settings(**overrides) -> Settings:
    values = {
        "model_mode": "demo",
        "database_path": ":memory:",
        "email_enabled": True,
        "resend_api_key": "re_test_only",
        "email_from": "EmoScope <no-reply@javierhenao.com>",
        "email_reply_to": "soporte@javierhenao.com",
        "email_hourly_limit": 20,
        "public_base_url": "http://127.0.0.1:8000",
    }
    values.update(overrides)
    return Settings(**values)


def _service(repository, settings, sender) -> EmailService:
    return EmailService(sender=sender, repository=repository, settings=settings)


def _csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


class TestEmailService:
    def test_disabled_without_configuration(self, repository, analysis):
        settings = _settings(email_enabled=False)
        sender = FakeSender()
        service = _service(repository, settings, sender)

        with pytest.raises(EmailNotConfigured):
            service.send(
                analysis=analysis,
                kind="report",
                recipient="persona@example.com",
                subject="Informe",
                message="",
                idempotency_key="send-1",
            )
        assert sender.sent == []

    def test_sends_report_and_stores_only_masked_recipient(self, repository, analysis):
        repository.save(analysis)
        settings = _settings()
        sender = FakeSender()
        service = _service(repository, settings, sender)

        delivery = service.send(
            analysis=analysis,
            kind="report",
            recipient="persona@example.com",
            subject="Informe",
            message="Revisar por favor",
            idempotency_key="send-1",
        )

        assert delivery.status == "sent"
        assert delivery.recipient_masked == "p***a@example.com"
        assert delivery.provider_id == "provider-1"
        assert len(sender.sent) == 1
        assert sender.sent[0].recipient == "persona@example.com"
        assert "persona@example.com" not in str(delivery)
        assert repository.get_email_delivery("send-1") == delivery

    def test_reply_requires_message(self, repository, analysis):
        service = _service(repository, _settings(), FakeSender())

        with pytest.raises(EmailValidationError):
            service.send(
                analysis=analysis,
                kind="reply",
                recipient="persona@example.com",
                subject="Respuesta",
                message="   ",
                idempotency_key="send-1",
            )

    def test_invalid_recipient_is_rejected(self, repository, analysis):
        service = _service(repository, _settings(), FakeSender())

        with pytest.raises(EmailValidationError):
            service.send(
                analysis=analysis,
                kind="report",
                recipient="no-es-correo",
                subject="Informe",
                message="",
                idempotency_key="send-1",
            )

    def test_idempotency_prevents_duplicate_send(self, repository, analysis):
        repository.save(analysis)
        sender = FakeSender()
        service = _service(repository, _settings(), sender)
        first = service.send(
            analysis=analysis,
            kind="report",
            recipient="persona@example.com",
            subject="Informe",
            message="",
            idempotency_key="send-1",
        )
        second = service.send(
            analysis=analysis,
            kind="report",
            recipient="persona@example.com",
            subject="Informe",
            message="",
            idempotency_key="send-1",
        )

        assert first == second
        assert len(sender.sent) == 1

    def test_rate_limit(self, repository, analysis):
        repository.save(analysis)
        sender = FakeSender()
        service = _service(repository, _settings(email_hourly_limit=1), sender)
        service.send(
            analysis=analysis,
            kind="report",
            recipient="persona@example.com",
            subject="Informe",
            message="",
            idempotency_key="send-1",
        )

        with pytest.raises(EmailRateLimited):
            service.send(
                analysis=analysis,
                kind="report",
                recipient="persona@example.com",
                subject="Informe",
                message="",
                idempotency_key="send-2",
            )

    def test_provider_error_is_recorded_as_failed(self, repository, analysis):
        repository.save(analysis)
        service = _service(repository, _settings(), FakeSender(fail=True))

        with pytest.raises(EmailProviderError):
            service.send(
                analysis=analysis,
                kind="report",
                recipient="persona@example.com",
                subject="Informe",
                message="",
                idempotency_key="send-1",
            )

        saved = repository.get_email_delivery("send-1")
        assert saved is not None
        assert saved.status == "failed"
        assert saved.error_code == "EmailProviderError"

    def test_render_reply_does_not_expose_internal_scores(self, analysis):
        subject, text, html = render_reply(
            analysis,
            base_url="http://127.0.0.1:8000",
            message="Gracias por escribirnos.",
        )

        assert "Respuesta" in subject
        assert "Gracias por escribirnos." in text
        assert str(analysis.sentiment_percent) not in text
        assert str(analysis.emotion_percent) not in html
        assert "urgencia" not in text.lower()

    def test_render_report_contains_masked_context(self, analysis):
        subject, text, html = render_report(
            analysis,
            base_url="http://127.0.0.1:8000",
        )

        assert "Informe" in subject
        assert analysis.text in text
        assert analysis.urgency_reason in text
        assert "Abrir en EmoScope" in html


class TestEmailRoutes:
    def test_email_page_requires_analysis(self, client):
        assert client.get("/analisis/no-existe/email").status_code == 404

    def test_email_disabled_returns_503(self, client, repository, analysis):
        repository.save(analysis)
        detail = client.get(f"/analisis/{analysis.id}")
        token = _csrf_token(detail.text)

        response = client.post(
            f"/analisis/{analysis.id}/email",
            data={
                "csrf_token": token,
                "kind": "report",
                "send_id": "send-1",
                "recipient": "persona@example.com",
                "subject": "Informe",
                "message": "",
            },
        )

        assert response.status_code == 503
        assert "no está configurado" in response.text

    def test_email_with_valid_token_and_fake_sender(self, settings, analyzer, repository, analysis):
        email_settings = settings.model_copy(
            update={
                "email_enabled": True,
                "resend_api_key": "re_test_only",
                "email_from": "EmoScope <no-reply@javierhenao.com>",
                "email_reply_to": "soporte@javierhenao.com",
            }
        )
        sender = FakeSender()
        app = create_app(
            settings=email_settings,
            analyzer=analyzer,
            repository=repository,
            email_sender=sender,
        )
        repository.save(analysis)
        with TestClient(app) as local_client:
            detail = local_client.get(f"/analisis/{analysis.id}")
            token = _csrf_token(detail.text)
            response = local_client.post(
                f"/analisis/{analysis.id}/email",
                data={
                    "csrf_token": token,
                    "kind": "report",
                    "send_id": "send-1",
                    "recipient": "persona@example.com",
                    "subject": "Informe",
                    "message": "Revisar",
                },
                follow_redirects=False,
            )

        assert response.status_code == 303
        assert response.headers["location"].endswith("?email=sent")
        assert len(sender.sent) == 1
        saved = repository.get_email_delivery("send-1")
        assert saved is not None
        assert saved.recipient_masked == "p***a@example.com"

    def test_reply_requires_consent(self, settings, analyzer, repository, analysis):
        email_settings = settings.model_copy(
            update={"email_enabled": True, "resend_api_key": "re_test_only"}
        )
        sender = FakeSender()
        app = create_app(
            settings=email_settings,
            analyzer=DemoAnalyzer(),
            repository=repository,
            email_sender=sender,
        )
        repository.save(analysis)
        with TestClient(app) as local_client:
            token = _csrf_token(local_client.get(f"/analisis/{analysis.id}").text)
            response = local_client.post(
                f"/analisis/{analysis.id}/email",
                data={
                    "csrf_token": token,
                    "kind": "reply",
                    "send_id": "send-1",
                    "recipient": "persona@example.com",
                    "subject": "Respuesta",
                    "message": "Hola",
                },
            )

        assert response.status_code == 400
        assert "autorización" in response.text
        assert sender.sent == []

    def test_email_post_without_csrf_is_forbidden(self, client, repository, analysis):
        repository.save(analysis)
        response = client.post(
            f"/analisis/{analysis.id}/email",
            data={
                "kind": "report",
                "send_id": "send-1",
                "recipient": "persona@example.com",
                "subject": "Informe",
            },
        )

        assert response.status_code == 403
