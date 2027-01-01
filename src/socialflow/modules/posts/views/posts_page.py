from socialflow.modules.posts.controllers.publishing_coordinator import (
    PublishingCoordinator,
)
from socialflow.modules.posts.controllers.wordpress_tag_preparation_coordinator import (
    WordPressTagPreparationCoordinator,
)
from socialflow.modules.posts.controllers.remote_media_coordinator import (
    RemoteMediaCoordinator,
)
from socialflow.modules.posts.controllers.remote_tags_coordinator import (
    RemoteTagsCoordinator,
)
from socialflow.modules.posts.controllers.wordpress_category_coordinator import (
    WordPressCategoryCoordinator,
)

from PySide6.QtCore import Qt, Signal
from collections.abc import Callable

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from PySide6.QtWidgets import (
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.ui.icons import set_button_icon
from socialflow.modules.posts.services.list_recent_publications import (
    ListRecentPublications,
)
from socialflow.modules.posts.services.list_remote_posts import (
    ListRemotePosts,
)
from socialflow.modules.posts.services.list_trashed_remote_posts import (
    ListTrashedRemotePosts,
)
from socialflow.modules.posts.services.restore_remote_post import (
    RestoreRemotePost,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_tags import ListTags
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.destination_content_preview import (
    DestinationContentPreview,
)
from socialflow.modules.posts.components.destination_preview_dialog import (
    DestinationPreviewDialog,
)
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.components.publish_status import PublishStatus
from socialflow.modules.posts.components.recent_posts_panel import RecentPostsPanel
from socialflow.modules.posts.components.remote_posts_panel import RemotePostsPanel
from socialflow.modules.posts.components.remote_trashed_posts_panel import (
    RemoteTrashedPostsPanel,
)
from socialflow.modules.posts.controllers.available_tags_coordinator import (
    AvailableTagsCoordinator,
)
from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.update_remote_post import (
    UpdateRemotePost,
)
from socialflow.modules.posts.services.trash_remote_post import (
    TrashRemotePost,
)
from socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator import (
    RemotePostLifecycleCoordinator,
)
from socialflow.modules.posts.controllers.trashed_posts_coordinator import (
    TrashedPostsCoordinator,
)
from socialflow.modules.posts.controllers.remote_post_editing_coordinator import (
    RemotePostEditingCoordinator,
)
from socialflow.modules.posts.controllers.wordpress_tag_preparation_controller import (
    WordPressTagPreparationController,
)
from socialflow.modules.posts.controllers.wordpress_tag_creation_controller import (
    WordPressTagCreationController,
)
from socialflow.modules.posts.services.list_remote_tags import (
    ListRemoteTags,
)
from socialflow.modules.posts.services.list_remote_categories import (
    ListRemoteCategories,
)

from socialflow.modules.posts.services.list_remote_media import (
    ListRemoteMedia,
)
from socialflow.modules.posts.views.create_post_view import CreatePostView
from socialflow.modules.posts.views.my_posts_view import MyPostsView
from socialflow.modules.posts.views.trash_view import TrashView
from socialflow.modules.posts.controllers.wordpress_category_creation_controller import (
    WordPressCategoryCreationController,
)


class PostsPage(QWidget):
    """Page for composing and publishing posts."""
    publishing_finished = Signal()
    notification_requested = Signal(object)

    def __init__(
        self,
        publish_post: PublishPost,
        list_accounts: ListAccounts,
        list_tags: ListTags,
        create_tag: CreateTag,
        list_recent_publications: ListRecentPublications,
        parent: QWidget | None = None,
        list_remote_posts: ListRemotePosts | None = None,
        update_remote_post: UpdateRemotePost | None = None,
        trash_remote_post: TrashRemotePost | None = None,
        list_trashed_remote_posts: ListTrashedRemotePosts | None = None,
        restore_remote_post: RestoreRemotePost | None = None,
        list_remote_tags: ListRemoteTags | None = None,
        wordpress_tag_preparation_controller: WordPressTagPreparationController | None = None,
        wordpress_tag_creation_controller: WordPressTagCreationController | None = None,
        list_remote_media: ListRemoteMedia | None = None,
        list_remote_categories: ListRemoteCategories | None = None,
        wordpress_category_creation_controller: (
            WordPressCategoryCreationController | None
        ) = None,
        destination_preview_builder: Callable[
             [Post, PublishingDestination],
             DestinationContentPreview,
        ] | None = None,
    ) -> None:
        super().__init__(parent)


        self._list_accounts = list_accounts
        self._list_recent_publications = list_recent_publications
        self._destination_preview_builder = (
            destination_preview_builder
        )

        self._initialize_composer(
            publish_post=publish_post,
            list_tags=list_tags,
            create_tag=create_tag,
        )

        self._initialize_publishing_workflow(
            publish_post=publish_post,
            wordpress_tag_preparation_controller=(
                wordpress_tag_preparation_controller
            ),
            wordpress_tag_creation_controller=wordpress_tag_creation_controller,
        )
        self._initialize_remote_post_workflows(
            list_recent_publications=list_recent_publications,
            list_remote_posts=list_remote_posts,
            list_remote_categories=list_remote_categories,
            wordpress_category_creation_controller=(
                wordpress_category_creation_controller
            ),
            update_remote_post=update_remote_post,
            list_remote_media=list_remote_media,
            list_trashed_remote_posts=list_trashed_remote_posts,
            trash_remote_post=trash_remote_post,
            restore_remote_post=restore_remote_post,
        )

        self._initialize_page_layout()

        self._connect_primary_signals()
        self._initialize_remote_tags(
            list_remote_tags=list_remote_tags,
        )

        self._connect_taxonomy_signals()
        self._connect_retry_invalidation_signals()

        self.refresh_accounts()
        self._trashed_posts.refresh()


    def _initialize_remote_tags(
        self,
        *,
        list_remote_tags: ListRemoteTags | None,
    ) -> None:
        """Initialize remote WordPress tag retrieval."""
        self._remote_tags = RemoteTagsCoordinator(
            list_remote_tags=list_remote_tags,
            selected_wordpress_account=(
                lambda: self._selected_wordpress_account()
            ),
            set_available_remote_tags=(
                lambda tags: self.remote_posts_panel.set_available_remote_tags(
                    tags
                )
            ),
            notify=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )


    def _connect_primary_signals(self) -> None:
        """Connect publishing and primary account selection signals."""
        self.post_editor.publish_requested.connect(
            self._publishing.publish
        )
        self.post_editor.preview_requested.connect(
            self._show_destination_preview
        )

        self.post_editor.account_selection_changed.connect(
            self._available_tags.refresh
        )

        self.post_editor.account_selection_changed.connect(
            self._refresh_recent_posts
        )
        self.post_editor.account_selection_changed.connect(
            self._remote_posts.refresh
        )
        self.post_editor.account_selection_changed.connect(
            self._trashed_posts.refresh
        )

    def _connect_taxonomy_signals(self) -> None:
        """Connect taxonomy and historical publication signals."""
        self.post_editor.account_selection_changed.connect(
            self._remote_tags.refresh
        )
        self.post_editor.account_selection_changed.connect(
            self._wordpress_categories.refresh
        )

        self.post_editor.add_category_button.clicked.connect(
            self._wordpress_categories.add_category
        )

        self.post_editor.tag_selector.tag_created.connect(
            self._available_tags.create_tag
        )

        self.recent_posts_panel.publication_selected.connect(
            self._load_publication
        )

    def _connect_retry_invalidation_signals(self) -> None:
        """Invalidate retry context when publication inputs change."""
        self.post_editor.text_editor.textChanged.connect(
            self._publishing.invalidate_retry
        )
        self.post_editor.title_editor.textChanged.connect(
            self._publishing.invalidate_retry
        )
        self.post_editor.language_controls.selector.currentIndexChanged.connect(
            self._publishing.invalidate_retry
        )
        self.post_editor.image_selector.selection_changed.connect(
            self._publishing.invalidate_retry
        )
        self.post_editor.tag_selector.selection_changed.connect(
            self._publishing.invalidate_retry
        )
        self.post_editor.category_selector.selection_changed.connect(
            self._publishing.invalidate_retry
        )

        self.post_editor.account_selection_changed.connect(
            self._publishing.invalidate_retry
        )


    def _initialize_page_layout(self) -> None:
        """Compose the post views, controls and tab layout."""
        self.create_post_view = CreatePostView(self)
        self.my_posts_view = MyPostsView(self)
        self.trash_view = TrashView(self)

        self.create_post_view.content_layout.addWidget(
            self.post_editor,
            1,
        )

        # Place New Post at the top-right of the composer.
        self.post_editor.composer_panel.layout().insertWidget(
            0,
            self.new_post_button,
            0,
            Qt.AlignmentFlag.AlignRight,
        )
        # Keep retry actions directly below Publish.
        publishing_layout = self.post_editor.publishing_panel.layout()
        publishing_layout.insertWidget(
            publishing_layout.count() - 1,
            self.retry_failed_button,
        )

        self.create_post_view.content_layout.addWidget(
            self.publish_status
        )

        # Keep WordPress posts and local history in the left column.
        self.remote_posts_panel.list_panel.layout().addWidget(
            self.recent_posts_panel
        )

        # The remote posts panel owns the two-column splitter.
        self.my_posts_view.content_layout.addWidget(
            self.remote_posts_panel
        )

        self.trash_view.content_layout.addWidget(
            self.remote_trashed_posts_panel
        )

        self.posts_tabs = QTabWidget(self)
        self.posts_tabs.addTab(
            self.create_post_view,
            "Create Post",
        )
        self.posts_tabs.addTab(
            self.my_posts_view,
            "My Posts",
        )
        self.posts_tabs.addTab(
            self.trash_view,
            "Trash",
        )

        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(self.posts_tabs)


    def _initialize_composer(
        self,
        *,
        publish_post: PublishPost,
        list_tags: ListTags,
        create_tag: CreateTag,
    ) -> None:
        """Initialize the composer, available tags and publishing controls."""
        self.post_editor = PostEditor(self)
        self.post_editor.preview_button.setVisible(
            self._destination_preview_builder is not None
        )
        self._available_tags = AvailableTagsCoordinator(
            list_tags=list_tags,
            create_tag=create_tag,
            selected_accounts=self.post_editor.selected_accounts,
            set_available_tags=(
                self.post_editor.tag_selector.set_available_tags
            ),
            parent=self,
        )
        self.post_editor.set_facebook_assisted_instagram_enabled(
            publish_post.is_facebook_assisted_instagram_enabled
        )

        self.new_post_button = QPushButton("New Post", self)
        set_button_icon(self.new_post_button, "plus")
        self.new_post_button.clicked.connect(
            self._start_new_post
        )

        self.retry_failed_button = QPushButton("Retry Failed", self)
        set_button_icon(self.retry_failed_button, "retry")
        self.retry_failed_button.setEnabled(False)

        self.publish_status = PublishStatus(self)

    def _initialize_publishing_workflow(
        self,
        *,
        publish_post: PublishPost,
        wordpress_tag_preparation_controller: WordPressTagPreparationController | None,
        wordpress_tag_creation_controller: WordPressTagCreationController | None,
    ) -> None:
        """Initialize publishing and WordPress tag preparation."""
        self._publishing = PublishingCoordinator(
            publish_post=publish_post,
            publish_status=self.publish_status,
            retry_failed_button=self.retry_failed_button,
            set_publishing_busy=(
                lambda busy: self.post_editor.set_publishing_busy(busy)
            ),
            facebook_assisted_instagram=(
                lambda: self.post_editor.is_facebook_assisted_instagram_enabled()
            ),
            get_wordpress_tag_preparation=(
                lambda: self._wordpress_tag_preparation
            ),
            refresh_recent_publications=(
                lambda: self._refresh_recent_posts()
            ),
            emit_notification=(
                lambda notification: self.notification_requested.emit(
                    notification
                )
            ),
            publishing_finished=self.publishing_finished.emit,
            parent=self,
        )

        self.retry_failed_button.clicked.connect(
            self._publishing.retry_failed
        )

        self._wordpress_tag_preparation = WordPressTagPreparationCoordinator(
            wordpress_tag_preparation_controller=(
                wordpress_tag_preparation_controller
            ),
            wordpress_tag_creation_controller=(
                wordpress_tag_creation_controller
            ),
            publish_status=self.publish_status,
            retry_failed_button=self.retry_failed_button,
            set_publishing_busy=(
                lambda busy: self.post_editor.set_publishing_busy(busy)
            ),
            publishing_workflow_is_busy=(
                lambda: self._publishing.is_busy()
            ),
            start_publishing=lambda request: self._publishing.start(request),
            build_failed_retry_request=(
                lambda: self._publishing.build_failed_retry_request()
            ),
            notify=lambda severity, title, message: (
                self._publishing.notify(severity, title, message)
            ),
            parent=self,
        )

    def _initialize_remote_post_workflows(
        self,
        *,
        list_recent_publications: ListRecentPublications,
        list_remote_posts: ListRemotePosts | None,
        list_remote_categories: ListRemoteCategories | None,
        wordpress_category_creation_controller: (
            WordPressCategoryCreationController | None
        ),
        update_remote_post: UpdateRemotePost | None,
        list_remote_media: ListRemoteMedia | None,
        list_trashed_remote_posts: ListTrashedRemotePosts | None,
        trash_remote_post: TrashRemotePost | None,
        restore_remote_post: RestoreRemotePost | None,
    ) -> None:
        """Initialize remote post retrieval, editing, media and lifecycle."""
        self.recent_posts_panel = RecentPostsPanel(
            list_recent_publications,
            self,
        )
        self.remote_posts_panel = RemotePostsPanel(self)
        self._remote_posts = RemotePostsCoordinator(
            list_remote_posts=list_remote_posts,
            selected_accounts=(
                lambda: self.post_editor.selected_accounts()
            ),
            remote_posts_panel=self.remote_posts_panel,
            sync_category_editing=(
                lambda: self._wordpress_categories.sync_editing()
            ),
            notify=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )

        self._wordpress_categories = WordPressCategoryCoordinator(
            list_remote_categories=list_remote_categories,
            wordpress_category_creation_controller=(
                wordpress_category_creation_controller
            ),
            selected_accounts=(
                lambda: self.post_editor.selected_accounts()
            ),
            category_selector=self.post_editor.category_selector,
            add_category_button=self.post_editor.add_category_button,
            category_name_input=self.post_editor.category_name_input,
            remote_posts_panel=self.remote_posts_panel,
            get_loaded_remote_posts_account=(
                lambda: self._remote_posts.loaded_account
            ),
            get_remote_post_updating_account=(
                lambda: self._remote_editing.updating_account
            ),
            is_remote_post_loading_shutting_down=(
                lambda: self._remote_posts.is_shutting_down
            ),
            notify_post_operation=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )

        self._remote_editing = RemotePostEditingCoordinator(
            update_remote_post=update_remote_post,
            selected_accounts=(
                lambda: self.post_editor.selected_accounts()
            ),
            remote_posts=self._remote_posts,
            remote_posts_panel=self.remote_posts_panel,
            is_trashing=lambda: self._remote_lifecycle.is_trashing,
            is_restoring=lambda: self._remote_lifecycle.is_restoring,
            sync_category_editing=(
                lambda: self._wordpress_categories.sync_editing()
            ),
            notify=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )
        self.remote_posts_panel.save_requested.connect(
            self._remote_editing.save
        )
        self.remote_posts_panel.save_with_tags_requested.connect(
            self._remote_editing.save_with_tags
        )
        self.remote_posts_panel.save_with_media_requested.connect(
            self._remote_editing.save_with_media
        )
        self.remote_posts_panel.save_with_status_requested.connect(
            self._remote_editing.save_with_status
        )
        self.remote_posts_panel.save_with_excerpt_requested.connect(
            self._remote_editing.save_with_excerpt
        )
        self.remote_posts_panel.save_with_title_requested.connect(
            self._remote_editing.save_with_title
        )
        self.remote_posts_panel.save_with_categories_requested.connect(
            self._remote_editing.save_with_categories
        )

        self._remote_media = RemoteMediaCoordinator(
            list_remote_media=list_remote_media,
            selected_wordpress_account=(
                lambda: self._selected_wordpress_account()
            ),
            remote_posts=self._remote_posts,
            remote_posts_panel=self.remote_posts_panel,
            notify=lambda severity, title, message: (
                self._notify_post_operation(
                    severity, title, message
                )
            ),
            parent=self,
        )
        self.remote_posts_panel.browse_media_requested.connect(
            self._remote_media.browse
        )

        self.remote_trashed_posts_panel = RemoteTrashedPostsPanel(self)
        self._trashed_posts = TrashedPostsCoordinator(
            list_trashed_remote_posts=list_trashed_remote_posts,
            selected_wordpress_account=(
                lambda: self._selected_wordpress_account()
            ),
            remote_trashed_posts_panel=self.remote_trashed_posts_panel,
            is_restoring=lambda: self._remote_lifecycle.is_restoring,
            notify=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )

        self.remote_trashed_posts_panel.refresh_requested.connect(
            self._trashed_posts.refresh
        )
        self._remote_lifecycle = RemotePostLifecycleCoordinator(
            trash_remote_post=trash_remote_post,
            restore_remote_post=restore_remote_post,
            selected_wordpress_account=(
                lambda: self._selected_wordpress_account()
            ),
            remote_posts=self._remote_posts,
            trashed_posts=self._trashed_posts,
            remote_posts_panel=self.remote_posts_panel,
            remote_trashed_posts_panel=self.remote_trashed_posts_panel,
            is_updating=(
                lambda: self._remote_editing.is_updating
            ),
            notify=lambda severity, title, message: (
                self._notify_post_operation(severity, title, message)
            ),
            parent=self,
        )

        self.remote_posts_panel.trash_requested.connect(
            self._remote_lifecycle.trash
        )
        self.remote_trashed_posts_panel.restore_requested.connect(
            self._remote_lifecycle.restore
        )

    def refresh_accounts(self) -> None:
        """Refresh the accounts available for publishing."""
        self.post_editor.set_accounts(
            self._list_accounts.execute()
        )


    def _selected_wordpress_account(self) -> Account | None:
        """Return the first selected WordPress account."""
        return next(
            (
                account
                for account in self.post_editor.selected_accounts()
                if account.destination == PublishingDestination.WORDPRESS
            ),
            None,
        )


    def _refresh_recent_posts(self) -> None:
        """Refresh history for the first selected account."""
        accounts = self.post_editor.selected_accounts()

        if not accounts:
            self.recent_posts_panel.set_account(None)
            return

        self.recent_posts_panel.set_account(accounts[0])

    def _show_destination_preview(
        self,
        post: Post,
    ) -> None:
        """Display offline previews of the current post."""
        builder = self._destination_preview_builder

        if builder is None:
            return

        try:
            previews = tuple(
                builder(post, destination)
                for destination in (
                    PublishingDestination.WORDPRESS,
                    PublishingDestination.FACEBOOK,
                    PublishingDestination.INSTAGRAM,
                )
            )

        except ValueError:
            self._notify_post_operation(
                severity=NotificationSeverity.ERROR,
                title="Preview unavailable",
                message=(
                    "The post content could not be "
                    "prepared for preview."
                ),
            )
            return

        dialog = DestinationPreviewDialog(
            previews=previews,
            parent=self,
        )

        try:
            dialog.exec()

        finally:
            dialog.deleteLater()

    def _start_new_post(self) -> None:
        """Reset the draft and clear previous publishing feedback."""
        if self._publishing.is_busy():
            return

        self.post_editor.new_post()
        self._publishing.invalidate_retry()
        self.publish_status.clear_status()

    def _load_publication(
            self,
            publication: Publication,
    ) -> None:
        """Load a historical publication into the post editor."""
        try:
            self.post_editor.load_post(publication.post)

        except ValueError:
            self._notify_post_operation(
                severity=NotificationSeverity.ERROR,
                title="Post restoration failed",
                message=(
                    "The saved post could not be restored safely. "
                    "Your current draft has not been changed."
                ),
            )


    def _notify_post_operation(
        self,
        severity: NotificationSeverity,
        title: str,
        message: str,
    ) -> None:
        """Emit credential-safe remote post operation feedback."""
        self.notification_requested.emit(
            Notification(
                severity=severity,
                title=title,
                message=message,
                source="posts",
            )
        )


    @property
    def publishing_is_running(self) -> bool:
        """Report whether background publishing is active."""
        return self._publishing.is_running

    def shutdown(self) -> None:
        """Stop background operations without restarting queued work."""
        self._available_tags.prepare_shutdown()

        self._remote_posts.prepare_shutdown()
        self._remote_editing.prepare_shutdown()
        self._remote_lifecycle.prepare_shutdown()
        self._trashed_posts.prepare_shutdown()

        self._remote_media.prepare_shutdown()

        self._wordpress_categories.prepare_shutdown()
        self._remote_tags.prepare_shutdown()

        self._available_tags.shutdown()

        self._remote_tags.shutdown()

        self._wordpress_categories.shutdown()

        self._remote_media.shutdown()

        self._remote_posts.shutdown()

        self._remote_editing.shutdown()

        self._remote_lifecycle.shutdown_trashing()

        self._trashed_posts.shutdown()

        self._remote_lifecycle.shutdown_restoring()

        self._wordpress_tag_preparation.prepare_shutdown()
        self._wordpress_tag_preparation.shutdown_preparation()

        self._publishing.shutdown()

        self._wordpress_tag_preparation.shutdown_creation()
