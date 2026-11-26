from collections.abc import Callable
from contextlib import suppress
from threading import RLock

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)


class RevisionTrackingCredentialStore(CredentialStore):
    """Track credential mutations without retaining secret values."""

    def __init__(
        self,
        credential_store: CredentialStore,
    ) -> None:
        self._credential_store = credential_store
        self._revisions: dict[str, int] = {}
        self._active_mutations: dict[str, int] = {}
        self._lock = RLock()
        self._listeners: list[Callable[[str, int], None]] = []

    def subscribe(
        self,
        listener: Callable[[str, int], None],
    ) -> None:
        """Register a credential revision listener."""
        with self._lock:
            if not any(
                existing is listener
                for existing in self._listeners
            ):
                self._listeners.append(listener)

    def unsubscribe(
        self,
        listener: Callable[[str, int], None],
    ) -> None:
        """Remove a previously registered revision listener."""
        with self._lock:
            self._listeners = [
                existing
                for existing in self._listeners
                if existing is not listener
            ]

    def _notify_revision_changed(
        self,
        key: str,
        revision: int,
        listeners: tuple[Callable[[str, int], None], ...],
    ) -> None:
        """Deliver revision changes outside the metadata lock."""
        for listener in listeners:
            with self._lock:
                registered = any(
                    existing is listener
                    for existing in self._listeners
                )

            if registered:
                with suppress(Exception):
                    listener(key, revision)

    def revision(self, key: str) -> int:
        """Return the current revision of a credential key."""
        with self._lock:
            return self._revisions.get(key, 0)

    def stable_revision(self, key: str) -> int | None:
        """Return the revision only when no mutation is active."""
        with self._lock:
            if self._active_mutations.get(key, 0) > 0:
                return None

            return self._revisions.get(key, 0)

    def _begin_mutation(self, key: str) -> None:
        """Atomically invalidate the revision and mark a mutation active."""
        with self._lock:
            self._revisions[key] = self._revisions.get(key, 0) + 1
            self._active_mutations[key] = (
                self._active_mutations.get(key, 0) + 1
            )
            revision = self._revisions[key]
            listeners = tuple(self._listeners)

        try:
            self._notify_revision_changed(
                key,
                revision,
                listeners,
            )
        except BaseException:
            # Dispatch was interrupted before the caller entered
            # its mutation cleanup boundary.
            self._end_mutation(key)
            raise

    def _end_mutation(self, key: str) -> None:
        """Release one active mutation without changing the revision."""
        with self._lock:
            remaining = self._active_mutations[key] - 1

            if remaining == 0:
                del self._active_mutations[key]
            else:
                self._active_mutations[key] = remaining

    def save(self, key: str, secret: str) -> None:
        """Invalidate the previous revision and store the secret."""
        self._begin_mutation(key)

        try:
            self._credential_store.save(key, secret)
        finally:
            self._end_mutation(key)

    def get(self, key: str) -> str | None:
        """Retrieve a credential without changing its revision."""
        return self._credential_store.get(key)

    def delete(self, key: str) -> None:
        """Invalidate the previous revision and delete the secret."""
        self._begin_mutation(key)

        try:
            self._credential_store.delete(key)
        finally:
            self._end_mutation(key)
