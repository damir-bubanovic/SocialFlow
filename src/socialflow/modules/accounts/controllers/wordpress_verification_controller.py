from PySide6.QtCore import QObject, QThread, Signal

from socialflow.modules.accounts.controllers.base_verification_controller import (
    BaseVerificationController,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.workers.wordpress_verification_worker import (
    WordPressVerificationWorker,
)


class WordPressVerificationController(BaseVerificationController):
    """Manage the lifetime of a WordPress verification worker."""

    def _create_thread(self) -> QThread:
        """Create the provider verification thread."""
        return QThread()

    def _create_worker(
        self,
        account: Account,
    ) -> WordPressVerificationWorker:
        """Create the provider verification worker."""
        return WordPressVerificationWorker(
            self._verifier,
            account,
        )
