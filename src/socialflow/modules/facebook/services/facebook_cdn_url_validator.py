"""Validation of trusted Facebook CDN image URLs."""
import re
from urllib.parse import urlsplit


_HOSTNAME_LABEL_PATTERN = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
)


def is_trusted_facebook_cdn_url(url: object) -> bool:
    """Return whether a URL is a trusted Facebook CDN image URL."""

    if not isinstance(url, str) or not url:
        return False

    if not url.isascii():
        return False

    if any(
        character.isspace()
        or ord(character) < 32
        or ord(character) == 127
        for character in url
    ):
        return False

    if "\\" in url or "#" in url:
        return False

    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return False

    if parsed.scheme != "https":
        return False

    if not hostname:
        return False

    if parsed.username is not None or parsed.password is not None:
        return False

    if port not in (None, 443):
        return False

    if parsed.netloc.lower() not in (
        hostname,
        f"{hostname}:443",
    ):
        return False

    if len(hostname) > 253:
        return False

    if any(
        _HOSTNAME_LABEL_PATTERN.fullmatch(label) is None
        for label in hostname.split(".")
    ):
        return False

    if (
        hostname != "fbcdn.net"
        and not hostname.endswith(".fbcdn.net")
    ):
        return False

    if not parsed.path or parsed.path == "/":
        return False

    return True
