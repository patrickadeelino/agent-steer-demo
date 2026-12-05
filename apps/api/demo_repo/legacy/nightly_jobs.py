"""Nightly job that resends unpaid invoices."""

from legacy.http_client import get


def resend_unpaid(base_url: str) -> bytes:
    return get(f"{base_url}/invoices?status=unpaid")
