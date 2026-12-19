import logging

from socialflow.modules.accounts.workers.base_discovery_worker import (
    BaseDiscoveryWorker,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.models.discovered_facebook_page import (
    DiscoveredFacebookPage,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)


logger = logging.getLogger(__name__)


class FacebookPageDiscoveryWorker(BaseDiscoveryWorker):
    """Discover Facebook Pages outside the UI thread."""

    _operation_name = "Facebook Page"
    _api_error_type = FacebookApiError
    _api_error_message = (
        "Could not discover Facebook Pages. "
        "Check your Facebook access token and permissions."
    )

    def __init__(
        self,
        discovery_service: FacebookPageDiscoveryService,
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
    ) -> list[DiscoveredFacebookPage]:
        return self._discovery_service.discover(
            user_access_token
        )