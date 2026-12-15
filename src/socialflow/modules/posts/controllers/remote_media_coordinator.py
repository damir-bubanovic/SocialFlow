from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QDialog, QWidget

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.components.remote_media_selection_dialog import (
    RemoteMediaSelectionDialog,
)
from socialflow.modules.posts.components.remote_posts_panel import (
    RemotePostsPanel,
)
from socialflow.modules.posts.controllers.remote_media_loading_controller import (
    RemoteMediaLoadingController,
)
from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)
from socialflow.modules.posts.services.list_remote_media import (
    ListRemoteMedia,
)


class RemoteMediaCoordinator(QObject):
    """Coordinate remote media retrieval and picker lifecycle."""

    def __init__(
        self,
        *,
        list_remote_media: ListRemoteMedia | None,
        selected_wordpress_account: Callable[[], Account | None],
        remote_posts: RemotePostsCoordinator,
        remote_posts_panel: RemotePostsPanel,
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)

        self._dialog_parent = parent
        self._selected_wordpress_account = selected_wordpress_account
        self._remote_posts = remote_posts
        self._remote_posts_panel = remote_posts_panel
        self._notify = notify

        self._remote_media_loading_controller = (
            RemoteMediaLoadingController(
                list_remote_media=list_remote_media,
                parent=self,
            )
            if list_remote_media is not None
            else None
        )
        self._remote_media_dialog: RemoteMediaSelectionDialog | None = None
        self._remote_media_loading_account: Account | None = None
        self._remote_media_loading_generation: int | None = None
        self._remote_media_selected_post_id: str | None = None
        self._remote_media_loading_shutting_down = False
        if self._remote_media_loading_controller is not None:
            self._remote_media_loading_controller.media_ready.connect(
                self._on_remote_media_loaded
            )
            self._remote_media_loading_controller.error_occurred.connect(
                self._on_remote_media_error
            )
            self._remote_media_loading_controller.finished.connect(
                self._on_remote_media_loading_finished
            )

    def browse(self) -> None:
        """Open the media picker and start loading WordPress images."""
        controller = self._remote_media_loading_controller

        if (
            controller is None
            or self._remote_media_loading_shutting_down
            or controller.is_running
            or self._remote_media_dialog is not None
        ):
            return

        account = self._selected_wordpress_account()

        if (
            account is None
            or account != self._remote_posts.loaded_account
            or not self._remote_posts_panel.browse_media_button.isEnabled()
        ):
            return

        dialog = RemoteMediaSelectionDialog(self._dialog_parent)
        dialog.show_loading()

        self._remote_media_dialog = dialog
        self._remote_media_loading_account = account
        self._remote_media_loading_generation = (
            self._remote_posts.generation
        )

        selected_row = self._remote_posts_panel.posts_list.currentRow()
        self._remote_media_selected_post_id = (
            self._remote_posts.loaded_posts[selected_row].remote_id
            if 0 <= selected_row < len(self._remote_posts.loaded_posts)
            else None
        )

        dialog.finished.connect(self._on_remote_media_dialog_finished)

        dialog.open()
        controller.start(account=account)

    def _is_current_remote_media_account(self) -> bool:
        """Check that the picker still belongs to the selected account."""
        return (
                not self._remote_media_loading_shutting_down
                and self._remote_media_dialog is not None
                and self._remote_media_loading_account is not None
                and self._remote_media_loading_account
                == self._remote_posts.loaded_account
                and self._remote_media_loading_account
                == self._selected_wordpress_account()
                and self._remote_media_loading_generation
                == self._remote_posts.generation
        )

    def _on_remote_media_loaded(self, media: tuple) -> None:
        """Display retrieved images in the active picker."""
        if not self._is_current_remote_media_account():
            return

        dialog = self._remote_media_dialog
        if dialog is not None:
            dialog.show_media(media)

    def _on_remote_media_error(self, _message: str) -> None:
        """Display a media retrieval error in the picker."""
        if not self._is_current_remote_media_account():
            return

        dialog = self._remote_media_dialog
        if dialog is not None:
            dialog.show_error(
                "WordPress media could not be retrieved."
            )
            self._notify(
                NotificationSeverity.ERROR,
                'Media retrieval failed',
                'WordPress media could not be retrieved.',
            )

    def _on_remote_media_loading_finished(self) -> None:
        """Retain the request account while its dialog is open."""
        if self._remote_media_dialog is None:
            self._remote_media_loading_account = None
            self._remote_media_loading_generation = None

    def _on_remote_media_dialog_finished(self, result: int) -> None:
        """Apply media only to the post that opened the picker."""
        dialog = self._remote_media_dialog
        if dialog is None:
            return

        selected_row = self._remote_posts_panel.posts_list.currentRow()

        current_post_id = (
            self._remote_posts.loaded_posts[selected_row].remote_id
            if 0 <= selected_row < len(self._remote_posts.loaded_posts)
            else None
        )

        selection_is_current = (
                self._is_current_remote_media_account()
                and self._remote_media_selected_post_id is not None
                and self._remote_media_selected_post_id == current_post_id
        )

        media_id = (
            dialog.selected_media_id()
            if result == QDialog.DialogCode.Accepted
            else None
        )

        self._remote_media_dialog = None
        self._remote_media_loading_account = None
        self._remote_media_loading_generation = None
        self._remote_media_selected_post_id = None

        if (
                media_id is not None
                and selection_is_current
                and self._remote_posts_panel.browse_media_button.isEnabled()
        ):
            self._remote_posts_panel.apply_selected_media(media_id)

        dialog.deleteLater()

    def prepare_shutdown(self) -> None:
        """Block callbacks and close the active media picker."""
        self._remote_media_loading_shutting_down = True

        if self._remote_media_dialog is not None:
            self._remote_media_dialog.reject()

    def shutdown(self) -> None:
        """Stop the background media loading controller."""
        if self._remote_media_loading_controller is not None:
            self._remote_media_loading_controller.shutdown()
