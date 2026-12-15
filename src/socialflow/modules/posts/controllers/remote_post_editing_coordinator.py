"""Coordinate asynchronous remote post editing."""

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
from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)
from socialflow.modules.posts.controllers.remote_post_updating_controller import (
    RemotePostUpdatingController,
)
from socialflow.modules.posts.services.update_remote_post import (
    UpdateRemotePost,
)


class RemotePostEditingCoordinator(QObject):
    """Own remote post update requests and their asynchronous lifecycle."""

    def __init__(
        self,
        *,
        update_remote_post: UpdateRemotePost | None,
        selected_accounts: Callable[[], tuple[Account, ...]],
        remote_posts: RemotePostsCoordinator,
        remote_posts_panel: RemotePostsPanel,
        is_trashing: Callable[[], bool],
        is_restoring: Callable[[], bool],
        sync_category_editing: Callable[[], None],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._selected_accounts = selected_accounts
        self._remote_posts = remote_posts
        self._remote_posts_panel = remote_posts_panel
        self._is_trashing = is_trashing
        self._is_restoring = is_restoring
        self._sync_category_editing = sync_category_editing
        self._notify = notify

        self._remote_post_updating_controller = (
            RemotePostUpdatingController(
                update_remote_post=update_remote_post,
                parent=self,
            )
            if update_remote_post is not None
            else None
        )
        self._remote_post_updating_generation: int | None = None
        self._remote_post_updating_account: Account | None = None
        self._remote_post_update_succeeded = False
        self._remote_post_updating_shutting_down = False
        if self._remote_post_updating_controller is not None:
            self._remote_post_updating_controller.post_updated.connect(
                self._on_remote_post_updated
            )
            self._remote_post_updating_controller.error_occurred.connect(
                self._on_remote_post_update_error
            )
            self._remote_post_updating_controller.finished.connect(
                self._on_remote_post_update_finished
            )

    @property
    def updating_account(self) -> Account | None:
        """Return the account associated with the active update."""
        return self._remote_post_updating_account

    @property
    def update_controller(self) -> RemotePostUpdatingController | None:
        """Return the controller used by lifecycle operation interlocks."""
        return self._remote_post_updating_controller

    @property
    def is_updating(self) -> bool:
        """Return whether a remote post update is running."""
        controller = self._remote_post_updating_controller
        return controller is not None and controller.is_running

    def save(
            self,
            remote_id: str,
            content: str,
            tags: tuple[int, ...] | None = None,
            featured_media_id: int | None = None,
            status: str | None = None,
            excerpt: str | None = None,
            title: str | None = None,
            categories: tuple[int, ...] | None = None,
    ) -> None:
        """Save an existing WordPress post asynchronously."""
        controller = self._remote_post_updating_controller

        if self._is_trashing():
            return
        if self._is_restoring():
            self._remote_posts_panel.restore_editing()
            return
        if (
                controller is None
                or self._remote_post_updating_shutting_down
                or controller.is_running
        ):
            self._remote_posts_panel.restore_editing()
            return

        account = next(
            (
                selected
                for selected in self._selected_accounts()
                if selected.destination == PublishingDestination.WORDPRESS
            ),
            None,
        )

        if (
                account is None
                or account != self._remote_posts.loaded_account
        ):
            self._remote_posts_panel.restore_editing()
            return

        if not any(
                post.remote_id == remote_id
                for post in self._remote_posts.loaded_posts
        ):
            self._remote_posts_panel.restore_editing()
            return

        try:
            post_id = int(remote_id)
        except (ValueError, TypeError):
            self._remote_posts_panel.status_label.setText(
                "Invalid WordPress post ID."
            )
            self._remote_posts_panel.restore_editing()
            return

        if post_id <= 0 or not content.strip():
            self._remote_posts_panel.restore_editing()
            return

        self._remote_post_updating_account = account
        self._remote_post_updating_generation = (
            self._remote_posts.generation
        )
        self._remote_post_update_succeeded = False
        self._remote_posts_panel.save_button.setEnabled(False)
        self._remote_posts_panel.content_editor.setEnabled(False)
        self._remote_posts_panel.post_title_editor.setEnabled(False)
        self._remote_posts_panel.excerpt_editor.setEnabled(False)
        self._remote_posts_panel.post_status_selector.setEnabled(False)
        self._remote_posts_panel.remote_tag_selector.tags_list.setEnabled(
            False
        )
        self._remote_posts_panel.remote_category_selector.setEnabled(False)
        self._remote_posts_panel.featured_media_checkbox.setEnabled(False)
        self._remote_posts_panel.featured_media_input.setEnabled(False)
        self._remote_posts_panel.status_label.setText(
            "Saving WordPress post..."
        )

        update_kwargs = {
            "account": account,
            "post_id": post_id,
            "content": content,
        }

        if tags is not None:
            update_kwargs["tags"] = tags

        if featured_media_id is not None:
            update_kwargs["featured_media_id"] = featured_media_id

        if status is not None:
            update_kwargs["status"] = status

        if excerpt is not None:
            update_kwargs["excerpt"] = excerpt

        if title is not None:
            update_kwargs["title"] = title

        if categories is not None:
            update_kwargs["categories"] = categories

        controller.start(**update_kwargs)

    def save_with_categories(
            self,
            remote_id: str,
            content: str,
            tags: tuple[int, ...] | None,
            featured_media_id: int | None,
            status: str | None,
            excerpt: str | None,
            title: str | None,
            categories: tuple[int, ...],
    ) -> None:
        """Forward explicitly changed WordPress categories."""
        if not isinstance(categories, tuple) or any(
                type(category_id) is not int or category_id <= 0
                for category_id in categories
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress category IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
            featured_media_id=featured_media_id,
            status=status,
            excerpt=excerpt,
            title=title,
            categories=categories,
        )

    def save_with_tags(
        self,
        remote_id: str,
        content: str,
        tags: tuple[int, ...],
    ) -> None:
        """Forward a tag-aware remote-post update."""
        if not isinstance(tags, tuple) or any(
            type(tag_id) is not int or tag_id <= 0
            for tag_id in tags
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress tag IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
        )

    def save_with_media(
        self,
        remote_id: str,
        content: str,
        tags: tuple[int, ...] | None,
        featured_media_id: int,
    ) -> None:
        """Forward a remote-post update involving featured media."""
        if tags is not None and (
            not isinstance(tags, tuple)
            or any(
                type(tag_id) is not int or tag_id <= 0
                for tag_id in tags
            )
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress tag IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        if (
            type(featured_media_id) is not int
            or featured_media_id < 0
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress featured media ID must be "
                "a non-negative integer."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
            featured_media_id=featured_media_id,
        )

    def save_with_excerpt(
        self,
        remote_id: str,
        content: str,
        tags: tuple[int, ...] | None,
        featured_media_id: int | None,
        status: str | None,
        excerpt: str,
    ) -> None:
        """Forward an update containing a changed WordPress excerpt."""
        if type(excerpt) is not str:
            self._remote_posts_panel.status_label.setText(
                "WordPress excerpt must be a string."
            )
            self._remote_posts_panel.restore_editing()
            return

        if tags is not None and (
            not isinstance(tags, tuple)
            or any(
                type(tag_id) is not int or tag_id <= 0
                for tag_id in tags
            )
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress tag IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        if featured_media_id is not None and (
            type(featured_media_id) is not int
            or featured_media_id < 0
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress featured media ID must be "
                "a non-negative integer."
            )
            self._remote_posts_panel.restore_editing()
            return

        if status is not None and status not in (
            "draft", "pending", "private", "publish"
        ):
            self._remote_posts_panel.status_label.setText(
                "Unsupported WordPress post status."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
            featured_media_id=featured_media_id,
            status=status,
            excerpt=excerpt,
        )

    def save_with_title(
        self,
        remote_id: str,
        content: str,
        tags: tuple[int, ...] | None,
        featured_media_id: int | None,
        status: str | None,
        excerpt: str | None,
        title: str,
    ) -> None:
        """Forward an update containing a changed WordPress title."""
        if type(title) is not str or not title.strip():
            self._remote_posts_panel.status_label.setText(
                "WordPress post title must be a non-empty string."
            )
            self._remote_posts_panel.restore_editing()
            return

        if excerpt is not None and type(excerpt) is not str:
            self._remote_posts_panel.status_label.setText(
                "WordPress excerpt must be a string."
            )
            self._remote_posts_panel.restore_editing()
            return

        if tags is not None and (
            not isinstance(tags, tuple)
            or any(
                type(tag_id) is not int or tag_id <= 0
                for tag_id in tags
            )
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress tag IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        if featured_media_id is not None and (
            type(featured_media_id) is not int
            or featured_media_id < 0
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress featured media ID must be "
                "a non-negative integer."
            )
            self._remote_posts_panel.restore_editing()
            return

        if status is not None and status not in (
            "draft", "pending", "private", "publish"
        ):
            self._remote_posts_panel.status_label.setText(
                "Unsupported WordPress post status."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
            featured_media_id=featured_media_id,
            status=status,
            excerpt=excerpt,
            title=title,
        )

    def save_with_status(
            self,
            remote_id: str,
            content: str,
            tags: tuple[int, ...] | None,
            featured_media_id: int | None,
            status: str,
    ) -> None:
        """Forward a WordPress post update involving status."""
        if status not in (
                "draft",
                "pending",
                "private",
                "publish",
        ):
            self._remote_posts_panel.status_label.setText(
                "Unsupported WordPress post status."
            )
            self._remote_posts_panel.restore_editing()
            return

        if tags is not None and (
                not isinstance(tags, tuple)
                or any(
            type(tag_id) is not int or tag_id <= 0
            for tag_id in tags
        )
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress tag IDs must be positive integers."
            )
            self._remote_posts_panel.restore_editing()
            return

        if featured_media_id is not None and (
                type(featured_media_id) is not int
                or featured_media_id < 0
        ):
            self._remote_posts_panel.status_label.setText(
                "WordPress featured media ID must be "
                "a non-negative integer."
            )
            self._remote_posts_panel.restore_editing()
            return

        self.save(
            remote_id,
            content,
            tags=tags,
            featured_media_id=featured_media_id,
            status=status,
        )

    def _on_remote_post_updated(self) -> None:
        """Record a successful update."""
        if self._remote_post_updating_shutting_down:
            return

        self._remote_post_update_succeeded = True

    def _on_remote_post_update_error(
        self,
        _message: str,
    ) -> None:
        """Display update errors for the active account."""
        if self._remote_post_updating_shutting_down:
            return

        account = self._remote_post_updating_account

        if (
                account is None
                or account != self._remote_posts.loaded_account
                or self._remote_post_updating_generation
                != self._remote_posts.generation
        ):
            return

        self._remote_posts_panel.status_label.setText(
            "The WordPress post could not be updated."
        )
        self._remote_posts_panel.restore_editing()
        self._notify(
            NotificationSeverity.ERROR,
            'Post update failed',
            'The WordPress post could not be updated.',
        )

    def _on_remote_post_update_finished(self) -> None:
        """Refresh posts after the update thread has stopped."""
        if self._remote_post_updating_shutting_down:
            return

        account = self._remote_post_updating_account
        generation = self._remote_post_updating_generation
        succeeded = self._remote_post_update_succeeded

        self._remote_post_updating_account = None
        self._remote_post_updating_generation = None
        self._remote_post_update_succeeded = False

        if (
                account is None
                or account != self._remote_posts.loaded_account
                or generation != self._remote_posts.generation
        ):
            return

        if succeeded:
            self._remote_posts_panel.status_label.setText(
                "WordPress post updated successfully."
            )
            self._remote_posts.refresh()
            self._notify(
                NotificationSeverity.SUCCESS,
                'Post updated',
                'The WordPress post was updated successfully.',
            )
        else:
            self._sync_category_editing()
            self._remote_posts_panel.restore_editing()

    def prepare_shutdown(self) -> None:
        """Prevent further updates and ignore late callbacks."""
        self._remote_post_updating_shutting_down = True

    def shutdown(self) -> None:
        """Stop the background update controller."""
        if self._remote_post_updating_controller is not None:
            self._remote_post_updating_controller.shutdown()
