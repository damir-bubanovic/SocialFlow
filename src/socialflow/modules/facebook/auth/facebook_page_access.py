from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)


class FacebookPageAccessError(ValueError):
    """The configured Facebook Page could not be verified."""


def require_facebook_page_access(
    client: FacebookGraphClient,
    *,
    page_id: str,
    access_token: str,
) -> None:
    """Require the token to identify the configured Page."""

    if (
        not isinstance(page_id, str)
        or not page_id.strip().isascii()
        or not page_id.strip().isdecimal()
    ):
        raise FacebookPageAccessError("Invalid Facebook Page ID.")

    if not isinstance(access_token, str) or not access_token.strip():
        raise FacebookPageAccessError(
            "Facebook Page access token is missing."
        )

    response = client.get(
        path="me",
        access_token=access_token,
        params={"fields": "id,name"},
    )

    if not isinstance(response, dict):
        raise FacebookPageAccessError(
            "Invalid Facebook Page identity response."
        )

    if response.get("id") != page_id.strip():
        raise FacebookPageAccessError(
            "Facebook access token does not match the configured Page."
        )