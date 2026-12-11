"""Diagnóstico de configuración de Resend sin enviar correos."""

from __future__ import annotations

from emoscope.config import Settings


def _domain_from_sender(value: str) -> str:
    address = value.rsplit("<", 1)[-1].rstrip(">").strip()
    return address.partition("@")[2]


def main() -> int:
    settings = Settings()
    print(f"Email habilitado: {settings.email_enabled}")
    print(f"Remitente: {settings.email_from}")
    print(f"Reply-to: {settings.email_reply_to}")
    print(f"Límite por hora: {settings.email_hourly_limit}")
    print(f"URL pública: {settings.public_base_url}")
    if not settings.email_configured:
        print("Resend no configurado: define EMOSCOPE_EMAIL_ENABLED=true y la API key.")
        return 0

    domain = _domain_from_sender(settings.email_from)
    try:
        import resend

        resend.api_key = settings.resend_api_key
        response = resend.Domains.list()
    except Exception as exc:  # pragma: no cover - depende de la red/API
        print(
            "No se pudo listar dominios con esta API key "
            f"({type(exc).__name__}); si es de solo envío, verifica el dominio en Resend."
        )
        return 0

    if isinstance(response, dict):
        domains = response.get("data", [])
    else:
        domains = getattr(response, "data", [])

    def field(item, name: str):
        return item.get(name) if isinstance(item, dict) else getattr(item, name, None)

    match = next((item for item in domains if field(item, "name") == domain), None)
    if match is None:
        print(f"El dominio {domain} no aparece en la cuenta de Resend.")
        return 1
    status = field(match, "status") or "desconocido"
    print(f"Dominio {domain}: {status}")
    return 0 if status == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
