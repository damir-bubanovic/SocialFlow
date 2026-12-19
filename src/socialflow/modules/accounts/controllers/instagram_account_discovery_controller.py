from PySide6.QtCore import QObject

from socialflow.modules.accounts.controllers.base_discovery_controller import (
    BaseDiscoveryController,
)
from socialflow.modules.accounts.workers.instagram_account_discovery_worker import (
    InstagramAccountDiscoveryWorker,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


class InstagramAccountDiscoveryController(BaseDiscoveryController):
    """Manage the lifetime of an Instagram account discovery worker."""

    def __init__(
        self,
        discovery_service: InstagramAccountDiscoveryService,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._discovery_service = discovery_service

    def _create_worker(
        self,
        user_access_token: str,
    ) -> InstagramAccountDiscoveryWorker:
        return InstagramAccountDiscoveryWorker(
            self._discovery_service,
            user_access_token,
        )