from collections.abc import Callable

from PySide6.QtCore import QObject

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.services.list_remote_tags import ListRemoteTags
from socialflow.application.notifications.notification import NotificationSeverity
from socialflow.modules.posts.models.remote_tag import RemoteTag
from socialflow.modules.posts.controllers.remote_tag_loading_controller import RemoteTagLoadingController


class RemoteTagsCoordinator(QObject):
    """Coordinate remote WordPress tag retrieval and account changes."""

    def __init__(
        self,
        *,
        list_remote_tags: ListRemoteTags | None,
        selected_wordpress_account: Callable[[], Account | None],
        set_available_remote_tags: Callable[
            [tuple[RemoteTag, ...]], None
        ],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._selected_wordpress_account = selected_wordpress_account
        self._set_available_remote_tags = set_available_remote_tags
        self._notify = notify

        self._remote_tag_loading_controller = (
            RemoteTagLoadingController(
                list_remote_tags=list_remote_tags,
                parent=self,
            )
            if list_remote_tags is not None
            else None
        )
        self._remote_tags_generation = 0
        self._remote_tag_loading_generation: int | None = None
        self._remote_tag_loading_account: Account | None = None
        self._pending_remote_tag_account: Account | None = None
        self._loaded_remote_tags_account: Account | None = None
        self._loaded_remote_tags: tuple[RemoteTag, ...] = ()
        self._remote_tags_error: str | None = None
        self._remote_tag_loading_shutting_down = False
        if self._remote_tag_loading_controller is not None:
            self._remote_tag_loading_controller.tags_ready.connect(
                self._on_remote_tags_loaded
            )
            self._remote_tag_loading_controller.error_occurred.connect(
                self._on_remote_tags_error
            )
            self._remote_tag_loading_controller.finished.connect(
                self._on_remote_tag_loading_finished
            )

    def refresh(self) -> None:
        """Queue tag retrieval for the selected WordPress account."""
        if self._remote_tag_loading_shutting_down:
            return
        self._remote_tags_generation += 1

        account = self._selected_wordpress_account()

        self._loaded_remote_tags = ()
        self._loaded_remote_tags_account = None
        self._remote_tags_error = None
        self._pending_remote_tag_account = account

        self._set_available_remote_tags(())

        self._start_remote_tag_loading()

    def _start_remote_tag_loading(self) -> None:
        """Start the latest queued tag request when the worker is idle."""
        controller = self._remote_tag_loading_controller

        if (
            controller is None
            or self._remote_tag_loading_shutting_down
            or controller.is_running
        ):
            return

        account = self._pending_remote_tag_account
        self._pending_remote_tag_account = None

        if account is None:
            return

        self._remote_tag_loading_account = account
        self._remote_tag_loading_generation = (
            self._remote_tags_generation
        )
        controller.start(account)

    def _is_current_remote_tag_account(self) -> bool:
        """Reject results from an outdated account selection."""
        account = self._remote_tag_loading_account

        if account is None or self._remote_tag_loading_shutting_down:
            return False

        return (
                account == self._selected_wordpress_account()
                and self._pending_remote_tag_account is None
                and self._remote_tag_loading_generation
                == self._remote_tags_generation
        )

    def _on_remote_tags_loaded(
        self,
        tags: tuple[RemoteTag, ...],
    ) -> None:
        """Display remote tags only for the current WordPress account."""
        if not self._is_current_remote_tag_account():
            return

        self._loaded_remote_tags = tags
        self._loaded_remote_tags_account = (
            self._remote_tag_loading_account
        )
        self._remote_tags_error = None

        self._set_available_remote_tags(tags)

    def _on_remote_tags_error(self, _message: str) -> None:
        """Keep existing tag IDs available when name retrieval fails."""
        if not self._is_current_remote_tag_account():
            return

        self._loaded_remote_tags = ()
        self._loaded_remote_tags_account = None
        self._remote_tags_error = "WordPress tags could not be retrieved."

        self._set_available_remote_tags(())
        self._notify(
            NotificationSeverity.ERROR,
            'Tag retrieval failed',
            'WordPress tags could not be retrieved.',
        )

    def _on_remote_tag_loading_finished(self) -> None:
        """Start the latest queued request after thread cleanup."""
        self._remote_tag_loading_account = None
        self._remote_tag_loading_generation = None
        self._start_remote_tag_loading()

    def prepare_shutdown(self) -> None:
        """Prevent queued requests and discard cached remote tags."""
        self._remote_tag_loading_shutting_down = True
        self._pending_remote_tag_account = None
        self._loaded_remote_tags = ()
        self._loaded_remote_tags_account = None

    def shutdown(self) -> None:
        """Stop background retrieval without restarting queued work."""
        self.prepare_shutdown()

        if self._remote_tag_loading_controller is not None:
            self._remote_tag_loading_controller.shutdown()
