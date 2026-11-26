"""Thread-safe Qt delivery of credential revision changes."""

from threading import Lock

from PySide6.QtCore import QObject, Qt, Signal, Slot

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)


class CredentialRevisionBridge(QObject):
    """Deliver credential revision changes on the owning Qt thread."""

    revision_changed = Signal(str, object)
    _revision_queued = Signal(str, object)

    def __init__(
        self,
        credential_store: RevisionTrackingCredentialStore,
    ) -> None:
        super().__init__()

        self._credential_store = credential_store
        self._state_lock = Lock()
        self._closed = False

        self._revision_queued.connect(
            self._deliver_revision,
            Qt.ConnectionType.QueuedConnection,
        )

        # Preserve the exact callable identity for unsubscription.
        self._listener = self._queue_revision

        self._credential_store.subscribe(self._listener)

    def _queue_revision(
        self,
        key: str,
        revision: int,
    ) -> None:
        """Queue a revision change from any mutation thread."""
        with self._state_lock:
            if self._closed:
                return

            self._revision_queued.emit(key, revision)

    @Slot(str, object)
    def _deliver_revision(
        self,
        key: str,
        revision: int,
    ) -> None:
        """Deliver a queued revision change on the owning thread."""
        with self._state_lock:
            if self._closed:
                return

        self.revision_changed.emit(key, revision)

    def close(self) -> None:
        """Stop delivery and unregister the exact listener."""
        with self._state_lock:
            self._closed = True

        self._credential_store.unsubscribe(self._listener)
