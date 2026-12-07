import re
from urllib.parse import urlsplit


_INVALID_PERCENT_ESCAPE = re.compile(r"%(?![0-9a-fA-F]{2})")


def validate_https_media_url(value: str) -> None:
    """Validate the structure of an HTTPS media URL."""
    message = "A valid HTTPS media URL is required."

    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or any(
            character.isspace()
            or ord(character) < 32
            or ord(character) == 127
            for character in value
        )
        or _INVALID_PERCENT_ESCAPE.search(value)
    ):
        raise ValueError(message)

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError(message) from None

    if (
        parsed.scheme.lower() != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.netloc.endswith(":")
        or "%" in parsed.netloc
        or (port is not None and port <= 0)
    ):
        raise ValueError(message)