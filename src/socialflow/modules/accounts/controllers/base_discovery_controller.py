"""Shared account discovery thread lifecycle."""

from PySide6.QtCore import QObject, QThread, Signal, Slot

from socialflow.modules.accounts.workers.base_discovery_worker import (
    BaseDiscoveryWorker,
)


class BaseDiscoveryController(QObject):
    """Manage discovery worker and thread lifecycle."""

    result_ready = Signal(object)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._thread: QThread | None = None
        self._worker: BaseDiscoveryWorker | None = None

    def _create_worker(
        self,
        user_access_token: str,
    ) -> BaseDiscoveryWorker:
        """Create the provider-specific discovery worker."""
        raise NotImplementedError

    @property
    def is_running(self) -> bool:
        """Return whether discovery is in progress."""
        return self._thread is not None

    def start(self, user_access_token: str) -> None:
        """Start discovery in a background thread."""
        if self.is_running:
            return

        thread = QThread()
        worker = self._create_worker(user_access_token)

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

    @Slot()
    def _on_thread_finished(self) -> None:
        """Release references after the worker thread stops."""
        thread = self._thread

        if thread is None:
            return

        thread.wait()

        self._worker = None
        self._thread = None

        thread.deleteLater()
        self.finished.emit()

    def shutdown(self) -> None:
        """Wait for active discovery before releasing resources."""
        thread = self._thread

        if thread is None:
            return

        thread.quit()
        thread.wait()