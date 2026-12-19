from typing import Any

from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)


def parse_discovered_instagram_accounts(
    payload: dict[str, Any],
    *,
    limit: int,
) -> list[DiscoveredInstagramAccount]:
    """Parse one bounded Instagram account discovery response."""

    if not isinstance(payload, dict):
        raise InstagramApiError(
            message="Invalid Instagram account discovery response.",
        )

    data = payload.get("data")

    if not isinstance(data, list):
        raise InstagramApiError(
            message="Instagram account discovery data is missing.",
        )

    if len(data) > limit:
        raise InstagramApiError(
            message="Instagram discovery returned too many Pages.",
        )

    accounts: list[DiscoveredInstagramAccount] = []
    seen_instagram_ids: set[str] = set()
    seen_page_ids: set[str] = set()

    for item in data:
        if not isinstance(item, dict):
            raise InstagramApiError(
                message="Invalid Instagram account discovery entry.",
            )

        linked_account = item.get("instagram_business_account")

        # A Facebook Page without a linked Instagram account is valid.
        if linked_account is None:
            continue

        if not isinstance(linked_account, dict):
            raise InstagramApiError(
                message="Invalid linked Instagram account.",
            )

        try:
            account = DiscoveredInstagramAccount(
                instagram_user_id=linked_account.get("id"),
                username=linked_account.get("username"),
                facebook_page_id=item.get("id"),
                facebook_page_name=item.get("name"),
                access_token=item.get("access_token"),
            )
        except ValueError:
            raise InstagramApiError(
                message="Incomplete Instagram account discovery entry.",
            ) from None

        if account.instagram_user_id in seen_instagram_ids:
            raise InstagramApiError(
                message="Duplicate Instagram account in discovery response.",
            )

        if account.facebook_page_id in seen_page_ids:
            raise InstagramApiError(
                message="Duplicate Facebook Page in discovery response.",
            )

        seen_instagram_ids.add(account.instagram_user_id)
        seen_page_ids.add(account.facebook_page_id)

        accounts.append(account)

    return accounts