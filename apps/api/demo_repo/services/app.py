"""Routes of the billing API."""

from services.invoices import send


def handle_send(invoice_id: str) -> bytes:
    return send(invoice_id, provider_url="https://payments.example")
