import logging

from socialflow.modules.accounts.workers.base_discovery_worker import (
    BaseDiscoveryWorker,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


logger = logging.getLogger(__name__)


class InstagramAccountDiscoveryWorker(BaseDiscoveryWorker):
    """Discover Instagram accounts outside the UI thread."""

    _operation_name = "Instagram account"
    _api_error_type = InstagramApiError
    _api_error_message = (
        "Could not discover Instagram accounts. "
        "Check your Meta User Access Token and permissions."
    )

    def __init__(
        self,
        discovery_service: InstagramAccountDiscoveryService,
        user_access_token: str,
    ) -> None:
        super().__init__(
            user_access_token=user_access_token,
            logger=logger,
        )

        self._discovery_service = discovery_service

    def _discover(
        self,
        user_access_token: str,
    ) -> list[DiscoveredInstagramAccount]:
        return self._discovery_service.discover(
            user_access_token
        )