from PySide6.QtCore import QObject

from socialflow.modules.accounts.controllers.base_discovery_controller import (
    BaseDiscoveryController,
)
from socialflow.modules.accounts.workers.facebook_page_discovery_worker import (
    FacebookPageDiscoveryWorker,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)


class FacebookPageDiscoveryController(BaseDiscoveryController):
    """Manage the lifetime of a Facebook Page discovery worker."""

    def __init__(
        self,
        discovery_service: FacebookPageDiscoveryService,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._discovery_service = discovery_service

    def _create_worker(
        self,
        user_access_token: str,
    ) -> FacebookPageDiscoveryWorker:
        return FacebookPageDiscoveryWorker(
            self._discovery_service,
            user_access_token,
        )