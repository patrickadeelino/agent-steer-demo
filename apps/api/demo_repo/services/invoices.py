"""Sends invoices to the payment provider."""

from services.http import post


def send(invoice_id: str, provider_url: str) -> bytes:
    return post(f"{provider_url}/invoices/{invoice_id}", body=b"{}")
