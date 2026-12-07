import re
from urllib.parse import unquote, urlsplit


_INVALID_PERCENT_ESCAPE = re.compile(r"%(?![0-9a-fA-F]{2})")
_MAX_PATH_DECODING_ROUNDS = 8


def validate_wordpress_site_url(site_url: str) -> None:
    """Validate a WordPress HTTPS installation base URL."""
    message = "A valid HTTPS WordPress URL is required."

    if (
        not isinstance(site_url, str)
        or not site_url
        or "\\" in site_url
        or any(
            character.isspace()
            or ord(character) < 32
            or ord(character) == 127
            for character in site_url
        )
    ):
        raise ValueError(message)

    try:
        parsed = urlsplit(site_url)
        port = parsed.port
        hostname = parsed.hostname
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
        or "?" in site_url
        or "#" in site_url
        or _INVALID_PERCENT_ESCAPE.search(parsed.path)
    ):
        raise ValueError(message)

    decoded_path = parsed.path

    for _ in range(_MAX_PATH_DECODING_ROUNDS):
        path_segments = decoded_path.lower().split("/")

        if (
            "\\" in decoded_path
            or "wp-json" in path_segments
            or "." in path_segments
            or ".." in path_segments
            or any(
                ord(character) < 32 or ord(character) == 127
                for character in decoded_path
            )
        ):
            raise ValueError(message)

        next_path = unquote(decoded_path)

        if next_path == decoded_path:
            return

        decoded_path = next_path

    raise ValueError(message)