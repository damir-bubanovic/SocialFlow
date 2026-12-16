import base64


def build_wordpress_basic_authorization(
    username: str,
    application_password: str,
) -> str:
    """Build the Basic authorization header for WordPress REST requests."""
    credentials = f"{username}:{application_password}"
    encoded = base64.b64encode(
        credentials.encode("utf-8")
    ).decode("ascii")
    return f"Basic {encoded}"
