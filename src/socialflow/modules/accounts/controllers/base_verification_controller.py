"""Shared account verification thread lifecycle."""

from PySide6.QtCore import QObject, QThread, Signal

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.workers.base_verification_worker import (
    BaseVerificationWorker,
)


class BaseVerificationController(QObject):
    """Own verification worker and thread lifecycle management."""

    result_ready = Signal(object)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        verifier: ConnectionVerifier,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._verifier = verifier
        self._thread: QThread | None = None
        self._worker: BaseVerificationWorker | None = None

    def _create_thread(self) -> QThread:
        """Create a thread for the verification operation."""
        return QThread()

    def _create_worker(
        self,
        account: Account,
    ) -> BaseVerificationWorker:
        """Create the provider-specific verification worker."""
        raise NotImplementedError

    @property
    def is_running(self) -> bool:
        """Return whether verification is in progress."""
        return self._thread is not None

    def start(self, account: Account) -> None:
        """Start verification in a background thread."""
        if self.is_running:
            return

        thread = self._create_thread()
        worker = self._create_worker(account)
        worker.moveToThread(thread)

        self._thread = thread
        self._worker = worker

        thread.started.connect(worker.run)

        worker.finished.connect(self.result_ready.emit)
        worker.failed.connect(self.error_occurred.emit)

        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)

        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_thread_finished)

        thread.start()

    def _on_thread_finished(self) -> None:
        """Clean up after the worker thread has stopped."""
        thread = self._thread
        if thread is None:
            return

        thread.wait()
        self._worker = None
        self._thread = None

        thread.deleteLater()
        self.finished.emit()

    def shutdown(self) -> None:
        """Wait for an active verification before releasing resources."""
        thread = self._thread
        if thread is None:
            return

        thread.quit()
        thread.wait()
