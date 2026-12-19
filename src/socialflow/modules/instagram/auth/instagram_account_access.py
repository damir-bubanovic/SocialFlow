from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)


class InstagramAccountAccessError(ValueError):
    """The configured Instagram account could not be verified."""


def require_instagram_account_access(
    client: InstagramGraphClient,
    *,
    instagram_user_id: str,
    access_token: str,
) -> None:
    """Require the token to identify the configured Instagram account."""
    if (
        not isinstance(instagram_user_id, str)
        or not instagram_user_id.strip().isascii()
        or not instagram_user_id.strip().isdecimal()
    ):
        raise InstagramAccountAccessError(
            "Invalid Instagram user ID."
        )

    if not isinstance(access_token, str) or not access_token.strip():
        raise InstagramAccountAccessError(
            "Instagram access token is missing."
        )

    normalized_user_id = instagram_user_id.strip()

    response = client.get(
        path=normalized_user_id,
        access_token=access_token.strip(),
        params={"fields": "id,username"},
    )

    if not isinstance(response, dict):
        raise InstagramAccountAccessError(
            "Invalid Instagram account response."
        )

    returned_id = response.get("id")

    if (
        not isinstance(returned_id, str)
        or returned_id != normalized_user_id
    ):
        raise InstagramAccountAccessError(
            "Instagram returned an unexpected account ID."
        )