def validate_http_timeout(timeout: float) -> None:
    """Require a positive, finite HTTP client timeout."""
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not 0 < timeout < float("inf")
    ):
        raise ValueError("HTTP timeout must be positive and finite.")
