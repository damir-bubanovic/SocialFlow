
"""In-process notification delivery and bounded history."""

from collections.abc import Callable
from contextlib import suppress
from threading import RLock
from typing import TypeAlias

from socialflow.application.notifications.notification import Notification


NotificationListener: TypeAlias = Callable[[Notification], None]


class NotificationManager:
    """Distribute notifications without depending on Qt or providers."""

    def __init__(self, max_history: int = 100) -> None:
        if (
            not isinstance(max_history, int)
            or isinstance(max_history, bool)
            or max_history < 1
        ):
            raise ValueError("max_history must be a positive integer.")

        self._max_history = max_history
        self._lock = RLock()
        self._history: list[Notification] = []
        self._listeners: list[NotificationListener] = []

    @property
    def history(self) -> tuple[Notification, ...]:
        """Return an immutable snapshot, oldest notification first."""
        with self._lock:
            return tuple(self._history)

    def subscribe(self, listener: NotificationListener) -> None:
        """Register a listener once."""
        if not callable(listener):
            raise TypeError("listener must be callable.")

        with self._lock:
            if not any(
                    existing is listener
                    for existing in self._listeners
            ):
                self._listeners.append(listener)

    def unsubscribe(self, listener: NotificationListener) -> None:
        """Remove a previously registered listener."""
        with self._lock:
            self._listeners = [
                existing
                for existing in self._listeners
                if existing is not listener
            ]

    def publish(self, notification: Notification) -> None:
        """Store and distribute a notification.

        A failing listener must not prevent other listeners from
        receiving the notification.
        """
        if not isinstance(notification, Notification):
            raise TypeError("notification must be a Notification.")

        with self._lock:
            self._history.append(notification)

            if len(self._history) > self._max_history:
                del self._history[:-self._max_history]

            listeners = tuple(self._listeners)

        for listener in listeners:
            with self._lock:
                still_registered = any(
                    registered is listener
                    for registered in self._listeners
                )

            if not still_registered:
                continue

            # Callbacks execute outside the lock to avoid blocking
            # notification history and subscription operations.
            # Subscriber failures must not interrupt other listeners.
            with suppress(Exception):
                listener(notification)

    def clear(self) -> None:
        """Remove all stored notifications."""
        with self._lock:
            self._history.clear()
