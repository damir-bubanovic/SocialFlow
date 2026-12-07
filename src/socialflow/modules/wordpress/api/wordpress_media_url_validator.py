from socialflow.core.https_media_url_validator import (
    validate_https_media_url,
)


def validate_wordpress_media_url(source_url: str) -> None:
    """Validate an HTTPS WordPress media response URL."""
    try:
        validate_https_media_url(source_url)
    except ValueError:
        raise ValueError(
            "WordPress did not return a valid media URL."
        ) from None