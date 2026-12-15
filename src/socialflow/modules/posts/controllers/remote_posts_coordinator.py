"""Coordinate retrieval of active remote WordPress posts."""

from collections.abc import Callable

from PySide6.QtCore import QObject

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.components.remote_posts_panel import (
    RemotePostsPanel,
)
from socialflow.modules.posts.controllers.remote_post_loading_controller import (
    RemotePostLoadingController,
)
from socialflow.modules.posts.models.remote_post import RemotePost
from socialflow.modules.posts.services.list_remote_posts import (
    ListRemotePosts,
)


class RemotePostsCoordinator(QObject):
    """Own active post retrieval and account-session state."""

    def __init__(
        self,
        *,
        list_remote_posts: ListRemotePosts | None,
        selected_accounts: Callable[[], tuple[Account, ...]],
        remote_posts_panel: RemotePostsPanel,
        sync_category_editing: Callable[[], None],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._selected_accounts = selected_accounts
        self._remote_posts_panel = remote_posts_panel
        self._sync_category_editing = sync_category_editing
        self._notify = notify

        self._remote_post_loading_controller = (
            RemotePostLoadingController(
                list_remote_posts=list_remote_posts,
                parent=self,
            )
            if list_remote_posts is not None
            else None
        )
        self._remote_posts_generation = 0
        self._remote_post_loading_account: Account | None = None
        self._remote_post_loading_generation: int | None = None
        self._pending_remote_post_account: Account | None = None
        self._remote_post_loading_shutting_down = False
        self._loaded_remote_posts: tuple[RemotePost, ...] = ()
        self._loaded_remote_posts_account: Account | None = None
        self._remote_posts_error: str | None = None
        if self._remote_post_loading_controller is not None:
            self._remote_post_loading_controller.posts_ready.connect(
                self._on_remote_posts_loaded
            )
            self._remote_post_loading_controller.error_occurred.connect(
                self._on_remote_posts_error
            )
            self._remote_post_loading_controller.finished.connect(
                self._on_remote_post_loading_finished
            )

    @property
    def loaded_posts(self) -> tuple[RemotePost, ...]:
        """Return the currently loaded posts."""
        return self._loaded_remote_posts

    @property
    def loaded_account(self) -> Account | None:
        """Return the account whose posts are displayed."""
        return self._loaded_remote_posts_account

    @property
    def generation(self) -> int:
        """Return the current account-session generation."""
        return self._remote_posts_generation

    @property
    def is_shutting_down(self) -> bool:
        """Return whether retrieval shutdown has started."""
        return self._remote_post_loading_shutting_down

    def refresh(self) -> None:
        """Queue retrieval for the first selected WordPress account."""
        if self._remote_post_loading_shutting_down:
            return

        controller = self._remote_post_loading_controller
        if controller is None:
            return

        self._remote_posts_generation += 1
        account = next(
            (
                selected
                for selected in self._selected_accounts()
                if selected.destination == PublishingDestination.WORDPRESS
            ),
            None,
        )

        self._loaded_remote_posts = ()
        self._loaded_remote_posts_account = None
        self._remote_posts_panel.set_remote_categories_editable(False)
        self._remote_posts_error = None
        self._pending_remote_post_account = account
        if account is None:
            self._remote_posts_panel.show_empty()
        else:
            self._remote_posts_panel.show_loading()
        self._start_remote_post_loading()

    def _start_remote_post_loading(self) -> None:
        """Start the latest queued request once the controller is idle."""
        controller = self._remote_post_loading_controller
        if (
            controller is None
            or self._remote_post_loading_shutting_down
            or controller.is_running
        ):
            return

        account = self._pending_remote_post_account
        self._pending_remote_post_account = None
        if account is None:
            return

        self._remote_post_loading_account = account
        self._remote_post_loading_generation = (
            self._remote_posts_generation
        )
        controller.start(account)

    def _is_current_remote_post_account(self) -> bool:
        """Check whether the in-flight request still matches selection."""
        account = self._remote_post_loading_account
        if account is None or self._remote_post_loading_shutting_down:
            return False

        selected = next(
            (
                item
                for item in self._selected_accounts()
                if item.destination == PublishingDestination.WORDPRESS
            ),
            None,
        )
        return (
                account == selected
                and self._pending_remote_post_account is None
                and self._remote_post_loading_generation
                == self._remote_posts_generation
        )

    def _on_remote_posts_loaded(self, posts: tuple) -> None:
        """Display remote posts for the currently selected account."""
        if not self._is_current_remote_post_account():
            return

        self._loaded_remote_posts = posts
        self._loaded_remote_posts_account = (
            self._remote_post_loading_account
        )
        self._remote_posts_panel.show_posts(posts)
        self._sync_category_editing()

    def _on_remote_posts_error(self, _message: str) -> None:
        """Display remote retrieval errors."""
        if not self._is_current_remote_post_account():
            return

        self._loaded_remote_posts = ()
        self._loaded_remote_posts_account = None
        self._remote_posts_error = "WordPress posts could not be retrieved."
        self._remote_posts_panel.set_remote_categories_editable(False)
        self._remote_posts_panel.show_error(self._remote_posts_error)
        self._notify(
            NotificationSeverity.ERROR,
            'Post retrieval failed',
            'WordPress posts could not be retrieved.',
        )

    def _on_remote_post_loading_finished(self) -> None:
        """Process the latest request after worker thread cleanup."""
        self._remote_post_loading_account = None
        self._remote_post_loading_generation = None
        self._start_remote_post_loading()

    def prepare_shutdown(self) -> None:
        """Prevent queued retrieval from restarting."""
        self._remote_post_loading_shutting_down = True
        self._pending_remote_post_account = None

    def shutdown(self) -> None:
        """Stop the retrieval controller."""
        self.prepare_shutdown()

        if self._remote_post_loading_controller is not None:
            self._remote_post_loading_controller.shutdown()
