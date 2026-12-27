from typing import cast
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget

from socialflow.application.destination_preview_service import (
    build_destination_content_preview,
)
from socialflow.application.composition.account_composition import (
    build_account_composition,
)
from socialflow.application.composition.credential_composition import (
    build_credential_composition,
)
from socialflow.application.composition.provider_composition import (
    build_provider_composition,
)
from socialflow.application.composition.post_publishing_composition import (
    build_publish_post,
)
from socialflow.application.composition.publishing_composition import (
    InstagramImageProviderResolver,
    build_publishing_composition,
)
from socialflow.application.composition.storage_composition import (
    build_storage_composition,
)
from socialflow.application.composition.wordpress_composition import (
    build_wordpress_remote_composition,
    build_wordpress_taxonomy_composition,
)
from socialflow.modules.posts.controllers.wordpress_category_creation_controller import (
    WordPressCategoryCreationController,
)
from socialflow.modules.posts.services.unconfigured_publisher import (
    UnconfiguredPublisher,
)
from socialflow.ui.credential_revision_bridge import (
    CredentialRevisionBridge,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import data_directory
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.ui.navigation import Navigation
from socialflow.ui.settings_page import SettingsPage
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
)
from socialflow.modules.posts.repositories.json_language_appearance_repository import (
    JsonLanguageAppearanceRepository,
)
from socialflow.modules.posts.views.posts_page import PostsPage
from socialflow.modules.posts.controllers.wordpress_tag_preparation_controller import (
    WordPressTagPreparationController,
)
from socialflow.modules.posts.controllers.wordpress_tag_creation_controller import (
    WordPressTagCreationController,
)
from socialflow.modules.instagram.services.instagram_image_provider_config import (
    InstagramImageProviderConfig,
    InstagramImageProviderType,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)
from socialflow.modules.instagram.services.instagram_image_provider_factory import (
    InstagramImageProviderFactory,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)


class MainContent(QWidget):
    """Primary content area of the SocialFlow main window."""
    settings_notification_requested = Signal(Notification)

    def _resolve_instagram_image_provider(
            self,
            *,
            config: InstagramImageProviderConfig | None = None,
            factory: InstagramImageProviderFactory | None = None,
    ) -> InstagramImageUrlProvider | None:
        """Resolve the configured Instagram image-hosting backend."""
        if config is None:
            config = self.instagram_image_provider_config

        if factory is None:
            factory = self.instagram_image_provider_factory

        if config.provider_type is InstagramImageProviderType.UNCONFIGURED:
            return None

        return factory.create(config)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.navigation = Navigation(self)

        # Persistent paths and pending credential cleanup journal.
        paths = AppPaths(data_directory())

        cleanup_repository = JsonPendingCredentialCleanupRepository(
            paths.pending_credential_cleanup_file,
        )

        # Shared credential storage and services.
        credentials = build_credential_composition(
            cleanup_repository=cleanup_repository,
        )
        credential_store = credentials.credential_store
        save_wordpress_credentials = credentials.save_wordpress_credentials
        get_wordpress_credentials = credentials.get_wordpress_credentials
        delete_wordpress_credentials = credentials.delete_wordpress_credentials
        save_facebook_credentials = credentials.save_facebook_credentials
        get_facebook_credentials = credentials.get_facebook_credentials
        delete_facebook_credentials = credentials.delete_facebook_credentials
        save_instagram_credentials = credentials.save_instagram_credentials
        get_instagram_credentials = credentials.get_instagram_credentials
        delete_instagram_credentials = credentials.delete_instagram_credentials

        # Provider clients and connection services.
        providers = build_provider_composition(
            credential_store=credential_store,
        )
        facebook_page_discovery_service = providers.facebook_page_discovery_service
        facebook_publishing_service = providers.facebook_publishing_service
        self.wordpress_connection_verifier = providers.wordpress_connection_verifier
        self.facebook_connection_verifier = providers.facebook_connection_verifier
        instagram_graph_client = providers.instagram_graph_client
        self.instagram_connection_verifier = providers.instagram_connection_verifier
        instagram_account_discovery_service = (
            providers.instagram_account_discovery_service
        )

        # Persistent application storage.
        storage = build_storage_composition(paths)
        account_repository = storage.account_repository
        publication_repository = storage.publication_repository
        list_recent_publications = storage.list_recent_publications
        clock = storage.clock

        # Account management services.
        accounts = build_account_composition(
            paths=paths,
            account_repository=account_repository,
            cleanup_repository=cleanup_repository,
            credential_store=credential_store,
        )
        add_account = accounts.add_account
        list_accounts = accounts.list_accounts
        remove_account = accounts.remove_account
        remove_account_with_credential_cleanup = accounts.remove_account_with_credential_cleanup
        update_account = accounts.update_account
        update_instagram_account_identity = accounts.update_instagram_account_identity
        update_account_with_credential_cleanup = accounts.update_account_with_credential_cleanup

        wordpress_taxonomy = build_wordpress_taxonomy_composition(
            credential_store=credential_store,
        )
        wordpress_tag_client = wordpress_taxonomy.wordpress_tag_client
        wordpress_tag_creation_service = wordpress_taxonomy.wordpress_tag_creation_service
        list_tags = wordpress_taxonomy.list_tags
        create_tag = wordpress_taxonomy.create_tag
        list_remote_tags = wordpress_taxonomy.list_remote_tags
        wordpress_category_provider = wordpress_taxonomy.wordpress_category_provider
        list_remote_categories = wordpress_taxonomy.list_remote_categories

        # Publishing services.
        publisher = UnconfiguredPublisher()

        instagram_publishing_service = InstagramPublishingService(
            graph_client=instagram_graph_client,
        )

        self.instagram_image_provider_config = (
            InstagramImageProviderConfig(
                provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
            )
        )
        self.instagram_image_provider_factory = (
            InstagramImageProviderFactory()
        )

        wordpress_remote = build_wordpress_remote_composition(
            credential_store=credential_store,
        )
        wordpress_post_client = wordpress_remote.wordpress_post_client
        list_remote_posts = wordpress_remote.list_remote_posts
        list_trashed_remote_posts = wordpress_remote.list_trashed_remote_posts
        list_remote_media = wordpress_remote.list_remote_media
        update_remote_post = wordpress_remote.update_remote_post
        trash_remote_post = wordpress_remote.trash_remote_post
        restore_remote_post = wordpress_remote.restore_remote_post

        publishing = build_publishing_composition(
            publisher=publisher,
            credential_store=credential_store,
            facebook_publishing_service=facebook_publishing_service,
            instagram_publishing_service=instagram_publishing_service,
            wordpress_post_client=wordpress_post_client,
            wordpress_tag_client=wordpress_tag_client,
            get_instagram_config=lambda: self.instagram_image_provider_config,
            get_instagram_factory=lambda: self.instagram_image_provider_factory,
            resolve_instagram_image_provider=cast(
                InstagramImageProviderResolver,
                self._resolve_instagram_image_provider,
            ),
        )

        publisher_router = publishing.publisher_router
        create_publication_operation_snapshot = (
            publishing.create_publication_operation_snapshot
        )

        # Image preparation and post publishing.
        publish_post = build_publish_post(
            paths=paths,
            publisher_router=publisher_router,
            publication_repository=publication_repository,
            clock=clock,
            facebook_assisted_instagram=(
                lambda: self.instagram_image_provider_config.requires_publication_context()
            ),
            create_publication_operation_snapshot=(
                create_publication_operation_snapshot
            ),
        )

        # Posts page.
        self.posts_page = PostsPage(
            publish_post=publish_post,
            list_accounts=list_accounts,
            list_tags=list_tags,
            create_tag=create_tag,
            list_recent_publications=list_recent_publications,
            parent=self,
            list_remote_posts=list_remote_posts,
            update_remote_post=update_remote_post,
            trash_remote_post=trash_remote_post,
            list_trashed_remote_posts=list_trashed_remote_posts,
            restore_remote_post=restore_remote_post,
            wordpress_tag_preparation_controller=WordPressTagPreparationController(
                tag_creation_service=wordpress_tag_creation_service,
            ),
            wordpress_tag_creation_controller=WordPressTagCreationController(
                tag_creation_service=wordpress_tag_creation_service,
            ),
            list_remote_tags=list_remote_tags,
            list_remote_categories=list_remote_categories,
            wordpress_category_creation_controller=(
                WordPressCategoryCreationController(
                    category_provider=wordpress_category_provider,
                )
            ),
            list_remote_media=list_remote_media,
            destination_preview_builder=(
                build_destination_content_preview
            ),
        )

        # Accounts page with WordPress and Facebook credential management.
        credential_revision_bridge = CredentialRevisionBridge(
            credential_store=credential_store,
        )

        try:
            self.accounts_page = AccountsPage(
                add_account=add_account,
                list_accounts=list_accounts,
                remove_account=remove_account,
                update_account=update_account,
                remove_account_with_credential_cleanup=(
                    remove_account_with_credential_cleanup
                ),
                parent=self,
                wordpress_connection_verifier=self.wordpress_connection_verifier,
                facebook_connection_verifier=self.facebook_connection_verifier,
                instagram_connection_verifier=self.instagram_connection_verifier,
                save_wordpress_credentials=save_wordpress_credentials,
                delete_wordpress_credentials=delete_wordpress_credentials,
                get_wordpress_credentials=get_wordpress_credentials,
                save_facebook_credentials=save_facebook_credentials,
                get_facebook_credentials=get_facebook_credentials,
                delete_facebook_credentials=delete_facebook_credentials,
                save_instagram_credentials=save_instagram_credentials,
                get_instagram_credentials=get_instagram_credentials,
                delete_instagram_credentials=delete_instagram_credentials,
                update_account_with_credential_cleanup=(
                    update_account_with_credential_cleanup
                ),
                update_instagram_account_identity=(
                    update_instagram_account_identity
                ),
                facebook_page_discovery_service=facebook_page_discovery_service,
                instagram_account_discovery_service=(
                    instagram_account_discovery_service
                ),
                credential_revision_provider=credential_store.stable_revision,
                credential_revision_bridge=credential_revision_bridge,
            )
        except BaseException:
            credential_revision_bridge.close()
            raise

        self.accounts_page.accounts_changed.connect(
            self.posts_page.refresh_accounts
        )

        # Persistent editor appearance preferences.
        self._language_appearance_repository = (
            JsonLanguageAppearanceRepository(
                paths.language_appearance_file
            )
        )

        self.settings_page = SettingsPage(self)

        self.settings_startup_notification = (
            self._load_language_appearance_preferences()
        )

        self.settings_page.save_requested.connect(
            self._save_language_appearance_preferences
        )

        self._initialize_page_navigation()

    def _load_language_appearance_preferences(
            self,
    ) -> Notification | None:
        """Load stored preferences without blocking application startup."""
        notification = None

        try:
            preferences = (
                self._language_appearance_repository.load()
            )

        except (ValueError, OSError):
            preferences = (
                LanguageAppearancePreferences()
            )

            notification = Notification(
                severity=NotificationSeverity.WARNING,
                title="Settings could not be loaded",
                message=(
                    "Default language appearance settings are in use. "
                    "Saving new preferences will replace the previous "
                    "settings file."
                ),
                source="settings",
            )

        self.settings_page.set_preferences(
            preferences
        )

        self.posts_page.post_editor.set_language_appearance_preferences(
            preferences
        )

        return notification

    def _save_language_appearance_preferences(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Persist the selected language appearance preferences."""
        try:
            self._language_appearance_repository.save(
                preferences
            )

        except (ValueError, OSError):
            self.settings_notification_requested.emit(
                Notification(
                    severity=NotificationSeverity.ERROR,
                    title="Settings could not be saved",
                    message=(
                        "Language appearance preferences could not "
                        "be saved. Please try again."
                    ),
                    source="settings",
                )
            )
            return

        self.settings_page.set_preferences(
            preferences
        )

        self.posts_page.post_editor.set_language_appearance_preferences(
            preferences
        )

        self.settings_notification_requested.emit(
            Notification(
                severity=NotificationSeverity.SUCCESS,
                title="Settings saved",
                message=(
                    "Language appearance preferences have been saved."
                ),
                source="settings",
            )
        )

    def _initialize_page_navigation(self) -> None:
        """Configure the application page stack and navigation."""
        self.pages = QStackedWidget(self)
        self.pages.addWidget(self.posts_page)
        self.pages.addWidget(self.accounts_page)
        self.pages.addWidget(self.settings_page)

        layout = QVBoxLayout()
        layout.addWidget(self.navigation)
        layout.addWidget(self.pages)

        self.setLayout(layout)

        self.navigation.tab_bar.currentChanged.connect(
            self._show_selected_page
        )

    def _show_selected_page(self, index: int) -> None:
        """Display the page selected in the primary navigation."""
        if index == Navigation.POSTS_INDEX:
            self.pages.setCurrentWidget(self.posts_page)

        elif index == Navigation.ACCOUNTS_INDEX:
            self.pages.setCurrentWidget(self.accounts_page)

        elif index == Navigation.SETTINGS_INDEX:
            self.pages.setCurrentWidget(self.settings_page)