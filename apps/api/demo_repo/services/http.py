"""HTTP client used by the API."""

import urllib.request

DEFAULT_TIMEOUT = 10  # seconds


def post(url: str, body: bytes, timeout: float = DEFAULT_TIMEOUT) -> bytes:
    request = urllib.request.Request(url, data=body, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()
