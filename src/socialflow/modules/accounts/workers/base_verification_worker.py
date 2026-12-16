"""Shared account connection verification worker."""

import logging

from PySide6.QtCore import QObject, Signal, Slot

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)
from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)


class BaseVerificationWorker(QObject):
    """Own verification execution and safe outcome delivery."""

    finished = Signal(object)
    failed = Signal(str)

    _provider_name: str
    _unexpected_errors: tuple[type[Exception], ...]

    def __init__(
        self,
        verifier: ConnectionVerifier,
        account: Account,
    ) -> None:
        super().__init__()
        self._verifier = verifier
        self._account = account

    def _get_logger(self) -> logging.Logger:
        """Return the originating provider worker logger."""
        raise NotImplementedError

    @Slot()
    def run(self) -> None:
        """Verify the account and emit the outcome."""
        try:
            result: ConnectionResult = self._verifier.verify(
                self._account
            )
        except CredentialStorageError:
            self.failed.emit(
                f"Could not access stored {self._provider_name} credentials."
            )
            return
        except self._unexpected_errors as error:
            self._get_logger().error(
                f"Unexpected {self._provider_name} verification failure: %s",
                type(error).__name__,
            )
            self.failed.emit(
                f"{self._provider_name} connection verification failed unexpectedly."
            )
            return

        self.finished.emit(result)
