"""Coordinate retrieval of trashed remote WordPress posts."""

from collections.abc import Callable

from PySide6.QtCore import QObject

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.components.remote_trashed_posts_panel import (
    RemoteTrashedPostsPanel,
)
from socialflow.modules.posts.controllers.remote_trashed_post_loading_controller import (
    RemoteTrashedPostLoadingController,
)
from socialflow.modules.posts.models.remote_post import RemotePost
from socialflow.modules.posts.services.list_trashed_remote_posts import (
    ListTrashedRemotePosts,
)


class TrashedPostsCoordinator(QObject):
    """Own Trash retrieval and its account-session state."""

    def __init__(
        self,
        *,
        list_trashed_remote_posts: ListTrashedRemotePosts | None,
        selected_wordpress_account: Callable[[], Account | None],
        remote_trashed_posts_panel: RemoteTrashedPostsPanel,
        is_restoring: Callable[[], bool],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._selected_wordpress_account = selected_wordpress_account
        self._remote_trashed_posts_panel = remote_trashed_posts_panel
        self._is_restoring = is_restoring
        self._notify = notify

        self._remote_trashed_post_loading_controller = (
            RemoteTrashedPostLoadingController(
                list_trashed_remote_posts=list_trashed_remote_posts,
                parent=self,
            )
            if list_trashed_remote_posts is not None
            else None
        )
        self._remote_trashed_post_loading_shutting_down = False
        self._trashed_posts_generation = 0
        self._trashed_post_loading_account: Account | None = None
        self._trashed_post_loading_generation: int | None = None
        self._pending_trashed_post_account: Account | None = None
        self._loaded_trashed_posts: tuple[RemotePost, ...] = ()
        self._loaded_trashed_posts_account: Account | None = None
        if self._remote_trashed_post_loading_controller is not None:
            self._remote_trashed_post_loading_controller.posts_ready.connect(
                self._on_trashed_posts_loaded
            )
            self._remote_trashed_post_loading_controller.error_occurred.connect(
                self._on_trashed_posts_error
            )
            self._remote_trashed_post_loading_controller.finished.connect(
                self._on_trashed_post_loading_finished
            )

    @property
    def loaded_posts(self) -> tuple[RemotePost, ...]:
        """Return the currently loaded trashed posts."""
        return self._loaded_trashed_posts

    @property
    def loaded_account(self) -> Account | None:
        """Return the account whose Trash is displayed."""
        return self._loaded_trashed_posts_account

    @property
    def generation(self) -> int:
        """Return the current Trash account-session generation."""
        return self._trashed_posts_generation

    def refresh(self) -> None:
        """Queue Trash retrieval for the selected WordPress account."""
        if self._remote_trashed_post_loading_shutting_down:
            return

        controller = self._remote_trashed_post_loading_controller
        if controller is None:
            return

        self._trashed_posts_generation += 1
        account = self._selected_wordpress_account()

        self._loaded_trashed_posts = ()
        self._loaded_trashed_posts_account = None
        self._pending_trashed_post_account = account

        if account is None:
            self._remote_trashed_posts_panel.show_empty()
        else:
            self._remote_trashed_posts_panel.show_loading()

        if self._is_restoring():
            self._remote_trashed_posts_panel.set_restoring(True)

        self._start_trashed_post_loading()

    def _start_trashed_post_loading(self) -> None:
        """Start the latest Trash request when its controller is idle."""
        controller = self._remote_trashed_post_loading_controller

        if (
            controller is None
            or self._remote_trashed_post_loading_shutting_down
            or controller.is_running
        ):
            return

        account = self._pending_trashed_post_account
        self._pending_trashed_post_account = None

        if account is None:
            return

        self._trashed_post_loading_account = account
        self._trashed_post_loading_generation = (
            self._trashed_posts_generation
        )
        controller.start(account)

    def _is_current_trashed_post_account(self) -> bool:
        """Reject Trash results from an outdated account selection."""
        account = self._trashed_post_loading_account

        if (
            account is None
            or self._remote_trashed_post_loading_shutting_down
        ):
            return False

        return (
            account == self._selected_wordpress_account()
            and self._pending_trashed_post_account is None
            and self._trashed_post_loading_generation
            == self._trashed_posts_generation
        )

    def _on_trashed_posts_loaded(
        self,
        posts: tuple[RemotePost, ...],
    ) -> None:
        """Display Trash results only for the current account."""
        if not self._is_current_trashed_post_account():
            return

        self._loaded_trashed_posts = posts
        self._loaded_trashed_posts_account = (
            self._trashed_post_loading_account
        )
        self._remote_trashed_posts_panel.show_posts(posts)

        if self._is_restoring():
            self._remote_trashed_posts_panel.set_restoring(True)

    def _on_trashed_posts_error(self, _message: str) -> None:
        """Display a Trash retrieval error for the current account."""
        if not self._is_current_trashed_post_account():
            return

        self._loaded_trashed_posts = ()
        self._loaded_trashed_posts_account = None
        self._remote_trashed_posts_panel.show_error(
            "Trashed WordPress posts could not be retrieved."
        )

        if self._is_restoring():
            self._remote_trashed_posts_panel.set_restoring(True)

        self._notify(
            NotificationSeverity.ERROR,
            "Trash retrieval failed",
            "Trashed WordPress posts could not be retrieved.",
        )

    def _on_trashed_post_loading_finished(self) -> None:
        """Continue with the latest queued request after cleanup."""
        self._trashed_post_loading_account = None
        self._trashed_post_loading_generation = None
        self._start_trashed_post_loading()

    def prepare_shutdown(self) -> None:
        """Prevent queued Trash retrieval from restarting."""
        self._remote_trashed_post_loading_shutting_down = True
        self._pending_trashed_post_account = None

    def shutdown(self) -> None:
        """Stop the Trash retrieval controller."""
        self.prepare_shutdown()

        if self._remote_trashed_post_loading_controller is not None:
            self._remote_trashed_post_loading_controller.shutdown()
