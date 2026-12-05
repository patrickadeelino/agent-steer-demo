"""HTTP client used by the nightly jobs."""

import urllib.request

TIMEOUT = 5  # seconds


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
        return response.read()
