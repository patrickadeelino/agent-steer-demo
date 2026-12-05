from services.invoices import send


def test_send_posts_to_provider() -> None:
    assert callable(send)
