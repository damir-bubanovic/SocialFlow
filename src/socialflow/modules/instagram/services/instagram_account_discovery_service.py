from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.mappers.instagram_account_parser import (
    parse_discovered_instagram_accounts,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)


class InstagramAccountDiscoveryService:
    """Discover Instagram accounts linked to accessible Facebook Pages."""

    DEFAULT_LIMIT = 25
    MAX_LIMIT = 100

    def __init__(
        self,
        client: InstagramGraphClient,
        limit: int = DEFAULT_LIMIT,
    ) -> None:
        if not isinstance(client, InstagramGraphClient):
            raise ValueError(
                "An Instagram Graph API client is required."
            )

        if (
            type(limit) is not int
            or not 1 <= limit <= self.MAX_LIMIT
        ):
            raise ValueError(
                "Invalid Instagram account discovery limit."
            )

        self._client = client
        self._limit = limit

    def discover(
        self,
        user_access_token: str,
    ) -> list[DiscoveredInstagramAccount]:
        """Discover linked accounts using a Meta User Access Token."""

        if (
            not isinstance(user_access_token, str)
            or not user_access_token.strip()
        ):
            raise ValueError(
                "A Meta User Access Token is required."
            )

        payload = self._client.get(
            path="me/accounts",
            access_token=user_access_token.strip(),
            params={
                "fields": (
                    "id,name,access_token,"
                    "instagram_business_account{id,username}"
                ),
                "limit": str(self._limit),
            },
        )

        return parse_discovered_instagram_accounts(
            payload,
            limit=self._limit,
        )