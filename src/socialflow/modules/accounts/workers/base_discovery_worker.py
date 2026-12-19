"""Shared account discovery worker."""

import logging

from PySide6.QtCore import QObject, Signal, Slot


class BaseDiscoveryWorker(QObject):
    """Own discovery execution and credential-safe outcome delivery."""

    finished = Signal(object)
    failed = Signal(str)

    _operation_name: str
    _api_error_type: type[Exception]
    _api_error_message: str

    def __init__(
        self,
        user_access_token: str,
        logger: logging.Logger,
    ) -> None:
        super().__init__()

        self._user_access_token = user_access_token
        self._logger = logger

    def _discover(
        self,
        user_access_token: str,
    ) -> object:
        """Execute the provider-specific discovery operation."""
        raise NotImplementedError

    @Slot()
    def run(self) -> None:
        """Discover accounts and emit a safe result or error."""

        result: object = None
        failure_message: str | None = None

        try:
            result = self._discover(self._user_access_token)

        except self._api_error_type as error:
            self._logger.warning(
                "%s discovery failed: %s",
                self._operation_name,
                type(error).__name__,
            )
            failure_message = self._api_error_message

        # noinspection PyBroadException
        except Exception as error:
            self._logger.error(
                "Unexpected %s discovery failure: %s",
                self._operation_name,
                type(error).__name__,
            )
            failure_message = (
                f"{self._operation_name} discovery failed unexpectedly."
            )

        finally:
            # Release the discovery credential before delivering results.
            self._user_access_token = ""

        if failure_message is not None:
            self.failed.emit(failure_message)
            return

        self.finished.emit(result)