"""Coordinate Trash and Restore operations for remote posts."""

from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMessageBox, QWidget

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.components.remote_posts_panel import (
    RemotePostsPanel,
)
from socialflow.modules.posts.components.remote_trashed_posts_panel import (
    RemoteTrashedPostsPanel,
)
from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)
from socialflow.modules.posts.controllers.trashed_posts_coordinator import (
    TrashedPostsCoordinator,
)
from socialflow.modules.posts.controllers.remote_post_trashing_controller import (
    RemotePostTrashingController,
)
from socialflow.modules.posts.controllers.remote_post_restoring_controller import (
    RemotePostRestoringController,
)
from socialflow.modules.posts.controllers.remote_post_updating_controller import (
    RemotePostUpdatingController,
)
from socialflow.modules.posts.services.trash_remote_post import TrashRemotePost
from socialflow.modules.posts.services.restore_remote_post import RestoreRemotePost


class RemotePostLifecycleCoordinator(QObject):
    """Own confirmed Trash and Restore operations and their session state."""

    def __init__(
        self,
        *,
        trash_remote_post: TrashRemotePost | None,
        restore_remote_post: RestoreRemotePost | None,
        selected_wordpress_account: Callable[[], Account | None],
        remote_posts: RemotePostsCoordinator,
        trashed_posts: TrashedPostsCoordinator,
        remote_posts_panel: RemotePostsPanel,
        remote_trashed_posts_panel: RemoteTrashedPostsPanel,
        get_update_controller: Callable[
            [], RemotePostUpdatingController | None
        ],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)

        self._dialog_parent = parent
        self._selected_wordpress_account = selected_wordpress_account
        self._remote_posts = remote_posts
        self._trashed_posts = trashed_posts
        self._remote_posts_panel = remote_posts_panel
        self._remote_trashed_posts_panel = remote_trashed_posts_panel
        self._get_update_controller = get_update_controller
        self._notify = notify

        self._remote_post_trashing_controller = (
            RemotePostTrashingController(
                trash_remote_post=trash_remote_post,
                parent=self,
            )
            if trash_remote_post is not None
            else None
        )
        self._remote_post_restoring_controller = (
            RemotePostRestoringController(
                restore_remote_post=restore_remote_post,
                parent=self,
            )
            if restore_remote_post is not None
            else None
        )
        self._remote_post_restoring_shutting_down = False
        self._remote_post_restoring_account: Account | None = None
        self._remote_post_restoring_generation: int | None = None
        self._remote_post_restoring_succeeded = False
        if self._remote_post_restoring_controller is not None:
            self._remote_post_restoring_controller.post_restored.connect(
                self._on_remote_post_restored
            )
            self._remote_post_restoring_controller.error_occurred.connect(
                self._on_remote_post_restore_error
            )
            self._remote_post_restoring_controller.finished.connect(
                self._on_remote_post_restore_finished
            )
        self._remote_post_trashing_shutting_down = False
        self._remote_post_trashing_account: Account | None = None
        self._remote_post_trashing_generation: int | None = None
        self._remote_post_trashing_succeeded = False
        if self._remote_post_trashing_controller is not None:
            self._remote_post_trashing_controller.post_trashed.connect(
                self._on_remote_post_trashed
            )
            self._remote_post_trashing_controller.error_occurred.connect(
                self._on_remote_post_trash_error
            )
            self._remote_post_trashing_controller.finished.connect(
                self._on_remote_post_trash_finished
            )

    @property
    def is_trashing(self) -> bool:
        """Return whether a Trash operation is active."""
        controller = self._remote_post_trashing_controller
        return controller is not None and controller.is_running

    @property
    def is_restoring(self) -> bool:
        """Return whether a Restore operation is active."""
        controller = self._remote_post_restoring_controller
        return controller is not None and controller.is_running

    def trash(self, remote_id: str) -> None:
        """Confirm and start moving a selected post to Trash."""
        controller = self._remote_post_trashing_controller
        update_controller = self._get_update_controller()
        restore_controller = self._remote_post_restoring_controller

        if (
            controller is None
            or self._remote_post_trashing_shutting_down
            or controller.is_running
            or (
                update_controller is not None
                and update_controller.is_running
            )
            or (
                restore_controller is not None
                and restore_controller.is_running
            )
        ):
            return

        account = self._selected_wordpress_account()

        if (
            account is None
            or account != self._remote_posts.loaded_account
        ):
            return

        row = self._remote_posts_panel.posts_list.currentRow()

        if not 0 <= row < len(self._remote_posts.loaded_posts):
            return

        post = self._remote_posts.loaded_posts[row]

        if post.remote_id != remote_id:
            return

        try:
            post_id = int(remote_id)
        except (TypeError, ValueError):
            return

        if post_id <= 0:
            return

        confirmation = QMessageBox.question(
            self._dialog_parent,
            "Move WordPress post to Trash",
            (
                "Move the selected WordPress post to Trash?\n\n"
                f"Title: {post.title or '(Untitled)'}\n"
                f"Post ID: {post_id}\n\n"
                "This does not permanently delete the post."
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        # Revalidate selection after the modal confirmation.
        if (
            self._remote_post_trashing_shutting_down
            or controller.is_running
                or (
                update_controller is not None
                and update_controller.is_running
            )
                or (
                restore_controller is not None
                and restore_controller.is_running
            )
                or account != self._selected_wordpress_account()
            or account != self._remote_posts.loaded_account
            or self._remote_posts_panel.posts_list.currentRow() != row
            or row >= len(self._remote_posts.loaded_posts)
            or self._remote_posts.loaded_posts[row].remote_id != remote_id
        ):
            return

        self._remote_post_trashing_account = account
        self._remote_post_trashing_generation = (
            self._remote_posts.generation
        )
        self._remote_post_trashing_succeeded = False

        self._remote_posts_panel.set_trashing(True)
        self._remote_posts_panel.status_label.setText(
            "Moving WordPress post to Trash..."
        )

        controller.start(
            account=account,
            post_id=post_id,
        )

    def restore(self, remote_id: str) -> None:
        """Confirm restoring a trashed WordPress post as a draft."""
        controller = self._remote_post_restoring_controller
        trash_controller = self._remote_post_trashing_controller
        update_controller = self._get_update_controller()

        if (
            controller is None
            or self._remote_post_restoring_shutting_down
            or controller.is_running
            or (
                trash_controller is not None
                and trash_controller.is_running
            )
            or (
                update_controller is not None
                and update_controller.is_running
            )
        ):
            return

        account = self._selected_wordpress_account()

        if (
            account is None
            or account != self._trashed_posts.loaded_account
        ):
            return

        post = self._remote_trashed_posts_panel.selected_post()

        if (
            post is None
            or post.remote_id != remote_id
            or post not in self._trashed_posts.loaded_posts
        ):
            return

        try:
            post_id = int(remote_id)
        except (TypeError, ValueError):
            return

        if post_id <= 0:
            return

        confirmation = QMessageBox.question(
            self._dialog_parent,
            "Restore WordPress post",
            (
                "Restore this WordPress post from Trash?\n\n"
                f"Title: {post.title or '(Untitled)'}\n"
                f"Post ID: {post_id}\n\n"
                "The post will be restored as a Draft. "
                "It will not be published automatically."
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if confirmation != QMessageBox.StandardButton.Yes:
            return

        # Revalidate after the modal dialog.
        if (
            self._remote_post_restoring_shutting_down
            or controller.is_running
            or (
                trash_controller is not None
                and trash_controller.is_running
            )
            or (
                update_controller is not None
                and update_controller.is_running
            )
            or account != self._selected_wordpress_account()
            or account != self._trashed_posts.loaded_account
            or self._remote_trashed_posts_panel.selected_post() != post
            or post not in self._trashed_posts.loaded_posts
        ):
            return

        self._remote_post_restoring_account = account
        self._remote_post_restoring_generation = (
            self._trashed_posts.generation
        )
        self._remote_post_restoring_succeeded = False

        self._remote_trashed_posts_panel.set_restoring(True)
        self._remote_trashed_posts_panel.status_label.setText(
            "Restoring WordPress post as Draft..."
        )

        controller.start(
            account=account,
            post_id=post_id,
        )

    def _on_remote_post_trashed(self) -> None:
        """Record a confirmed successful Trash operation."""
        if not self._remote_post_trashing_shutting_down:
            self._remote_post_trashing_succeeded = True

    def _on_remote_post_trash_error(self, _message: str) -> None:
        """Report a Trash failure without removing the post."""
        if self._remote_post_trashing_shutting_down:
            return

        if (
            self._remote_post_trashing_account
            != self._remote_posts.loaded_account
            or self._remote_post_trashing_generation
            != self._remote_posts.generation
        ):
            return

        self._remote_posts_panel.status_label.setText(
            "The WordPress post could not be moved to Trash."
        )
        self._notify(
            NotificationSeverity.ERROR,
            'Unable to move post to Trash',
            'The WordPress post could not be moved to Trash.',
        )

    def _on_remote_post_trash_finished(self) -> None:
        """Refresh only after confirmed success and thread cleanup."""
        if self._remote_post_trashing_shutting_down:
            return

        account = self._remote_post_trashing_account
        generation = self._remote_post_trashing_generation
        succeeded = self._remote_post_trashing_succeeded

        self._remote_post_trashing_account = None
        self._remote_post_trashing_generation = None
        self._remote_post_trashing_succeeded = False

        if (
            account is None
            or account != self._remote_posts.loaded_account
            or generation != self._remote_posts.generation
        ):
            return

        if succeeded:
            self._remote_posts_panel.status_label.setText(
                "WordPress post moved to Trash successfully."
            )
            self._remote_posts.refresh()
            self._trashed_posts.refresh()
            self._notify(
                NotificationSeverity.SUCCESS,
                'Post moved to Trash',
                'The WordPress post was moved to Trash successfully.',
            )
        else:
            self._remote_posts_panel.restore_editing()

    def _on_remote_post_restored(self) -> None:
        """Record a confirmed successful Restore operation."""
        if not self._remote_post_restoring_shutting_down:
            self._remote_post_restoring_succeeded = True

    def _on_remote_post_restore_error(self, _message: str) -> None:
        """Report Restore failure for the current account."""
        if self._remote_post_restoring_shutting_down:
            return

        if (
            self._remote_post_restoring_account
            != self._trashed_posts.loaded_account
            or self._remote_post_restoring_generation
            != self._trashed_posts.generation
        ):
            return

        self._remote_trashed_posts_panel.status_label.setText(
            "The WordPress post could not be restored."
        )
        self._notify(
            NotificationSeverity.ERROR,
            'Post restoration failed',
            'The WordPress post could not be restored.',
        )

    def _on_remote_post_restore_finished(self) -> None:
        """Refresh both lists after a successful Restore operation."""
        if self._remote_post_restoring_shutting_down:
            return

        account = self._remote_post_restoring_account
        generation = self._remote_post_restoring_generation
        succeeded = self._remote_post_restoring_succeeded

        self._remote_post_restoring_account = None
        self._remote_post_restoring_generation = None
        self._remote_post_restoring_succeeded = False

        if (
                account is None
                or account != self._selected_wordpress_account()
                or generation != self._trashed_posts.generation
        ):
            if self._trashed_posts.loaded_account is not None:
                self._remote_trashed_posts_panel.set_restoring(False)
            return

        if succeeded:
            self._trashed_posts.refresh()
            self._remote_posts.refresh()
            self._notify(
                NotificationSeverity.SUCCESS,
                'Post restored',
                'The WordPress post was restored successfully.',
            )
        else:
            self._remote_trashed_posts_panel.set_restoring(False)

    def prepare_shutdown(self) -> None:
        """Suppress late callbacks from both mutation operations."""
        self._remote_post_trashing_shutting_down = True
        self._remote_post_restoring_shutting_down = True

    def shutdown_trashing(self) -> None:
        """Stop the Trash mutation controller."""
        if self._remote_post_trashing_controller is not None:
            self._remote_post_trashing_controller.shutdown()

    def shutdown_restoring(self) -> None:
        """Stop the Restore mutation controller."""
        if self._remote_post_restoring_controller is not None:
            self._remote_post_restoring_controller.shutdown()
