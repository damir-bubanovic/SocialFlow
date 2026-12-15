import pytest
import json

from PySide6.QtWidgets import QStackedWidget, QWidget

from unittest.mock import Mock

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)

from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.instagram.services.instagram_image_provider_config import (
    InstagramImageProviderConfig,
    InstagramImageProviderType,
)
from socialflow.modules.instagram.services.instagram_image_provider_factory import (
    InstagramImageProviderFactory,
)
from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.controllers.facebook_page_discovery_controller import (
    FacebookPageDiscoveryController,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)
from socialflow.modules.accounts.controllers.instagram_verification_controller import (
    InstagramVerificationController,
)
from socialflow.modules.accounts.controllers.facebook_verification_controller import (
    FacebookVerificationController,
)
from socialflow.modules.posts.services.unconfigured_publisher import (
    UnconfiguredPublisher,
)
from socialflow.ui.main_content import MainContent
from socialflow.ui.navigation import Navigation
from socialflow.modules.posts.views.posts_page import PostsPage
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.modules.wordpress.auth.wordpress_connection_verifier import (
    WordPressConnectionVerifier,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import data_directory
from socialflow.modules.wordpress.adapters.wordpress_publisher import (
    WordPressPublisher,
)
from socialflow.modules.wordpress.api.urllib_wordpress_tag_client import (
    UrllibWordPressTagClient,
)
from socialflow.modules.posts.services.trash_remote_post import (
    TrashRemotePost,
)
from socialflow.modules.wordpress.adapters.wordpress_post_trasher import (
    WordPressPostTrasher,
)
from socialflow.modules.facebook.adapters.facebook_publisher import (
    FacebookPublisher,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.instagram.adapters.instagram_publisher import (
    InstagramPublisher,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.models.account_id import AccountId
from uuid import uuid4
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
)

from pathlib import Path

from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.instagram.services.facebook_backed_instagram_image_url_provider import (
    FacebookBackedInstagramImageUrlProvider,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)


@pytest.fixture(autouse=True)
def isolate_socialflow_data(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(
        "XDG_DATA_HOME",
        str(tmp_path),
    )


def test_main_content_is_widget(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(content, QWidget)


def test_main_content_instagram_publishing_remains_unconfigured(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    publisher = router.publisher_for(
        PublishingDestination.INSTAGRAM,
    )

    assert isinstance(publisher, UnconfiguredPublisher)

def test_main_content_contains_navigation(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(content.navigation, Navigation)


def test_main_content_contains_page_stack(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(content.pages, QStackedWidget)


def test_main_content_contains_posts_page(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(content.posts_page, PostsPage)


def test_main_content_contains_accounts_page(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(content.accounts_page, AccountsPage)

def test_main_content_wires_facebook_connection_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    verifier = content.facebook_connection_verifier

    assert isinstance(
        verifier,
        FacebookConnectionVerifier,
    )

    controller = (
        content.accounts_page._facebook_verification_controller
    )

    assert isinstance(
        controller,
        FacebookVerificationController,
    )
    assert controller._verifier is verifier
    assert isinstance(
        verifier._graph_client,
        FacebookGraphClient,
    )
    assert not controller.is_running

def test_main_content_wires_instagram_connection_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    verifier = content.instagram_connection_verifier

    assert isinstance(
        verifier,
        InstagramConnectionVerifier,
    )

    controller = (
        content.accounts_page._instagram_verification_controller
    )

    assert isinstance(
        controller,
        InstagramVerificationController,
    )
    assert controller._verifier is verifier
    assert isinstance(
        verifier._graph_client,
        InstagramGraphClient,
    )


def test_main_content_instagram_verifier_uses_shared_credential_store(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    instagram_verifier = content.instagram_connection_verifier
    facebook_verifier = content.facebook_connection_verifier

    assert (
        instagram_verifier._credential_store
        is facebook_verifier._credential_store
    )

def test_main_content_wires_instagram_credential_services(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    assert isinstance(
        page._save_instagram_credentials,
        SaveInstagramCredentials,
    )
    assert isinstance(
        page._get_instagram_credentials,
        GetInstagramCredentials,
    )
    assert isinstance(
        page._delete_instagram_credentials,
        DeleteInstagramCredentials,
    )


def test_main_content_instagram_credential_storage_is_guarded(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    save_service = page._save_instagram_credentials
    get_service = page._get_instagram_credentials
    delete_service = page._delete_instagram_credentials

    assert save_service is not None
    assert get_service is not None
    assert delete_service is not None

    # Saving uses the guarded store, while reads and deletes
    # share the original keyring with the connection verifier.
    assert (
        get_service._credential_store
        is content.instagram_connection_verifier._credential_store
    )
    assert (
        delete_service._credential_store
        is get_service._credential_store
    )

    guarded_store = save_service._credential_store
    assert (
        guarded_store._credential_store
        is get_service._credential_store
    )

def test_main_content_wires_facebook_account_services(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    accounts_page = content.accounts_page

    assert isinstance(
        accounts_page._save_facebook_credentials,
        SaveFacebookCredentials,
    )
    assert isinstance(
        accounts_page._get_facebook_credentials,
        GetFacebookCredentials,
    )
    assert isinstance(
        accounts_page._delete_facebook_credentials,
        DeleteFacebookCredentials,
    )

    controller = accounts_page._facebook_discovery_controller

    assert isinstance(
        controller,
        FacebookPageDiscoveryController,
    )
    assert isinstance(
        controller._discovery_service,
        FacebookPageDiscoveryService,
    )
    assert isinstance(
        controller._discovery_service._client,
        FacebookGraphClient,
    )


def test_posts_page_is_selected_by_default(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert content.pages.currentWidget() is content.posts_page


def test_accounts_navigation_shows_accounts_page(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.navigation.tab_bar.setCurrentIndex(
        Navigation.ACCOUNTS_INDEX
    )

    assert content.pages.currentWidget() is content.accounts_page


def test_posts_navigation_shows_posts_page(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.navigation.tab_bar.setCurrentIndex(
        Navigation.ACCOUNTS_INDEX
    )
    content.navigation.tab_bar.setCurrentIndex(
        Navigation.POSTS_INDEX
    )

    assert content.pages.currentWidget() is content.posts_page

def test_adding_account_refreshes_posts_page_accounts(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert (
        len(content.posts_page.post_editor.destination_selector._checkboxes)
        == 0
    )

    content.accounts_page.account_form.name_input.setText(
        "Main Facebook"
    )
    content.accounts_page.account_form.destination_input.setCurrentIndex(
        content.accounts_page.account_form.destination_input.findData(
            PublishingDestination.FACEBOOK
        )
    )
    content.accounts_page.account_form.add_button.click()

    checkboxes = (
        content.posts_page.post_editor.destination_selector._checkboxes
    )

    assert len(checkboxes) == 1
    assert checkboxes[0].text() == "Main Facebook (Facebook)"

def test_updating_account_refreshes_posts_page_accounts(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.accounts_page.account_form.name_input.setText(
        "Main Facebook"
    )
    content.accounts_page.account_form.destination_input.setCurrentIndex(
        content.accounts_page.account_form.destination_input.findData(
            PublishingDestination.FACEBOOK
        )
    )
    content.accounts_page.account_form.add_button.click()

    content.accounts_page.account_list.setCurrentRow(0)
    content.accounts_page.account_form.name_input.setText(
        "Updated Facebook"
    )
    content.accounts_page.update_button.click()

    checkboxes = (
        content.posts_page.post_editor.destination_selector._checkboxes
    )

    assert len(checkboxes) == 1
    assert checkboxes[0].text() == "Updated Facebook (Facebook)"


def test_removing_account_refreshes_posts_page_accounts(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.accounts_page.account_form.name_input.setText(
        "Main Facebook"
    )
    content.accounts_page.account_form.add_button.click()

    content.accounts_page.account_list.setCurrentRow(0)
    content.accounts_page.remove_button.click()

    assert (
        len(content.posts_page.post_editor.destination_selector._checkboxes)
        == 0
    )

def test_main_content_does_not_persist_unconfigured_publication(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(
        "XDG_DATA_HOME",
        str(tmp_path),
    )

    paths = AppPaths(data_directory())

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file
    )
    account_repository.add(account)

    content = MainContent()
    qtbot.addWidget(content)

    assert (
        len(
            content.posts_page
            .post_editor
            .destination_selector
            ._checkboxes
        )
        == 1
    )

    content.posts_page.post_editor.text_editor.setPlainText(
        "Persistent history test"
    )

    content.posts_page.post_editor.destination_selector._checkboxes[
        0
    ].setChecked(True)

    with qtbot.waitSignal(
            content.posts_page.publishing_finished,
            timeout=5000,
    ):
        content.posts_page.post_editor.publish_button.click()

    publication_repository = JsonPublicationRepository(
        paths.publications_file
    )

    publications = publication_repository.recent_for_account(
        account
    )

    assert publications == ()

def test_main_content_displays_unconfigured_publishing_error(
    qtbot,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file
    )
    account_repository.add(account)

    content = MainContent()
    qtbot.addWidget(content)

    editor = content.posts_page.post_editor

    editor.text_editor.setPlainText(
        "Testing unconfigured publishing"
    )

    editor.destination_selector._checkboxes[0].setChecked(True)

    with qtbot.waitSignal(
            content.posts_page.publishing_finished,
            timeout=5000,
    ):
        editor.publish_button.click()

    assert content.posts_page.publish_status.text() == (
        "Main Facebook — Failed: "
        "Publishing configuration needs attention."
    )

    assert (
        content.posts_page.publish_status.property("status")
        == "error"
    )

    publication_repository = JsonPublicationRepository(
        paths.publications_file
    )

    assert publication_repository.recent_for_account(account) == ()

def test_main_content_migrates_legacy_publications_on_startup(
    qtbot,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file
    )
    account_repository.add(account)

    legacy_publication = {
        "id": "12345678-1234-5678-1234-567812345678",
        "account": {
            "name": "Main Facebook",
            "destination": "facebook",
        },
        "post": {
            "text": "Legacy publication",
            "language": "EN",
        },
        "published_at": "2026-10-05T21:30:00",
    }

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.publications_file.write_text(
        json.dumps([legacy_publication]),
        encoding="utf-8",
    )

    # Initializing MainContent must trigger migration.
    content = MainContent()
    qtbot.addWidget(content)

    stored_publications = json.loads(
        paths.publications_file.read_text(
            encoding="utf-8",
        )
    )

    assert len(stored_publications) == 1

    assert (
        stored_publications[0]["account"]["id"]
        == str(account.id)
    )

    assert (
        stored_publications[0]["post"]["text"]
        == "Legacy publication"
    )

def test_main_content_initializes_wordpress_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.wordpress_connection_verifier,
        WordPressConnectionVerifier,
    )

def test_main_content_configures_wordpress_publisher_with_tag_client(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    account = Account(
        name="WordPress Tag Test",
        destination=PublishingDestination.WORDPRESS,
    )

    router = content.posts_page._publishing._publishing_controller._publish_post._publisher_router
    publisher = router.publisher_for_account(account)

    assert isinstance(publisher, WordPressPublisher)
    assert isinstance(
        publisher._tag_client,
        UrllibWordPressTagClient,
    )



def test_main_content_wires_wordpress_trash_controller(qtbot):
    content = MainContent()
    qtbot.addWidget(content)

    controller = (
        content.posts_page._remote_lifecycle._remote_post_trashing_controller
    )

    assert controller is not None
    assert not controller.is_running


def test_main_content_trash_controller_uses_wordpress_trasher(qtbot):
    content = MainContent()
    qtbot.addWidget(content)

    controller = (
        content.posts_page._remote_lifecycle._remote_post_trashing_controller
    )
    use_case = controller._trash_remote_post

    assert isinstance(use_case, TrashRemotePost)
    assert isinstance(
        use_case._trasher,
        WordPressPostTrasher,
    )

def test_main_content_wires_facebook_publisher(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    account = Account(
        name="Facebook Page Test",
        destination=PublishingDestination.FACEBOOK,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    publisher = router.publisher_for_account(account)

    assert isinstance(publisher, FacebookPublisher)
    assert isinstance(
        publisher._publishing_service,
        FacebookPublishingService,
    )
    assert isinstance(
        publisher._publishing_service._client,
        FacebookGraphClient,
    )


def test_main_content_wires_instagram_publisher(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    account = Account(
        name="Instagram Account Test",
        destination=PublishingDestination.INSTAGRAM,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    publisher = router.publisher_for_account(account)

    assert isinstance(publisher, InstagramPublisher)
    assert isinstance(
        publisher._publishing_service,
        InstagramPublishingService,
    )
    assert isinstance(
        publisher._publishing_service._graph_client,
        InstagramGraphClient,
    )
    assert (
        publisher._credential_store
        is content.instagram_connection_verifier._credential_store
    )
    assert publisher._image_url_provider is None

def test_main_content_initializes_facebook_backed_instagram_image_provider(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.instagram_image_provider_config,
        InstagramImageProviderConfig,
    )

    assert (
        content.instagram_image_provider_config.provider_type
        is InstagramImageProviderType.FACEBOOK_BACKED
    )

    assert isinstance(
        content.instagram_image_provider_factory,
        InstagramImageProviderFactory,
    )

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    assert publish_post.is_facebook_assisted_instagram_enabled()

    snapshot = publish_post._resolve_operation_snapshot()

    assert snapshot.facebook_assisted_instagram is True

    editor = content.posts_page.post_editor

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    editor.set_accounts((instagram,))
    editor.text_editor.setPlainText("Instagram content")
    editor.destination_selector._checkboxes[0].setChecked(True)

    assert not editor.publish_button.isEnabled()

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one Facebook Page."
    )

def test_main_content_resolves_unconfigured_instagram_provider_to_none(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    provider = content._resolve_instagram_image_provider()

    assert provider is None

@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_main_content_rejects_unavailable_instagram_image_provider(
    qtbot,
    provider_type: InstagramImageProviderType,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )

    with pytest.raises(
        ValueError,
        match="backend is not available",
    ):
        content._resolve_instagram_image_provider()

@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_main_content_resolves_registered_instagram_image_provider(
    qtbot,
    provider_type: InstagramImageProviderType,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    provider = Mock()

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )
    content.instagram_image_provider_factory = (
        InstagramImageProviderFactory(
            providers={
                provider_type: provider,
            },
        )
    )

    resolved_provider = content._resolve_instagram_image_provider()

    assert resolved_provider is provider
    provider.get_public_url.assert_not_called()

@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_main_content_supplies_registered_provider_to_instagram_publisher(
    qtbot,
    provider_type: InstagramImageProviderType,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    provider = Mock()

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )
    content.instagram_image_provider_factory = (
        InstagramImageProviderFactory(
            providers={
                provider_type: provider,
            },
        )
    )

    account = Account(
        name="Instagram Provider Wiring Test",
        destination=PublishingDestination.INSTAGRAM,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    publisher = router.publisher_for_account(account)

    assert isinstance(publisher, InstagramPublisher)
    assert publisher._image_url_provider is provider
    provider.get_public_url.assert_not_called()

@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_main_content_rejects_unavailable_instagram_provider_before_credentials(
    qtbot,
    monkeypatch,
    provider_type: InstagramImageProviderType,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )

    account = Account(
        name="Instagram Unavailable Provider Test",
        destination=PublishingDestination.INSTAGRAM,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    credential_get = Mock()
    graph_post = Mock()

    monkeypatch.setattr(
        content.instagram_connection_verifier._credential_store,
        "get",
        credential_get,
    )
    monkeypatch.setattr(
        content.instagram_connection_verifier._graph_client,
        "post",
        graph_post,
    )

    with pytest.raises(
        ValueError,
        match="backend is not available",
    ):
        router.publisher_for_account(account)

    credential_get.assert_not_called()
    graph_post.assert_not_called()

def test_main_content_instagram_publisher_rejects_missing_image_provider(
    qtbot,
    monkeypatch,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    account = Account(
        name="Instagram Missing Provider Test",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="17841400000000000",
            username="test_account",
        ),
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    publisher = router.publisher_for_account(account)

    assert isinstance(publisher, InstagramPublisher)
    assert publisher._image_url_provider is None

    credential_get = Mock(return_value="valid-access-token")

    monkeypatch.setattr(
        publisher._credential_store,
        "get",
        credential_get,
    )

    post = Mock()
    post.source.tags = ()
    post.source.images = (Mock(),)
    post.images = ()

    graph_post = Mock()

    monkeypatch.setattr(
        publisher._publishing_service._graph_client,
        "post",
        graph_post,
    )

    with pytest.raises(
        PublisherNotConfiguredError,
        match="image URL provider",
    ):
        publisher.publish(post)

    credential_get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(account)
    )
    graph_post.assert_not_called()


# qtbot ensures QApplication exists before MainContent constructs widgets.
def test_main_content_does_not_recover_when_accounts_file_is_missing(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    assert not paths.accounts_file.exists()

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file
    )
    journal.add(key)

    deleted_keys = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(
        OSError,
        match="Account storage is missing",
    ):
        MainContent()

    assert deleted_keys == []
    assert journal.all() == (key,)

def test_main_content_recovers_orphaned_facebook_credentials_on_startup(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    # Existing account storage is required for safe recovery.
    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == [key]
    assert journal.all() == ()


def test_main_content_recovers_orphaned_instagram_credentials_on_startup(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text("[]", encoding="utf-8")

    account_id = AccountId(uuid4())
    key = f"instagram:{account_id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == [key]
    assert journal.all() == ()


def test_main_content_preserves_pending_instagram_cleanup_on_failure(
    qtbot,
    monkeypatch,
) -> None:
    # Ensure QApplication exists before constructing MainContent.
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text("[]", encoding="utf-8")

    account_id = AccountId(uuid4())
    key = f"instagram:{account_id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def fail_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)
        raise OSError("Simulated keyring deletion failure")

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        fail_delete,
    )

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely delete account credentials",
    ):
        MainContent()

    assert deleted_keys == [key]
    assert journal.all() == (key,)


def test_main_content_preserves_instagram_token_for_existing_account(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == []
    assert account_repository.all() == (account,)
    assert journal.all() == ()


def test_main_content_recovers_instagram_token_after_conversion_to_facebook(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    # The account still exists, but its destination has changed.
    account = Account(
        name="Converted Facebook Account",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    # A crash occurred after updating account metadata but before
    # deleting the obsolete Instagram token.
    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    # Recovery must check both account ID and destination.
    assert deleted_keys == [key]

    # Account metadata must remain unchanged.
    assert account_repository.all() == (account,)

    # Completed cleanup must be removed from the journal.
    assert journal.all() == ()

def test_main_content_preserves_pending_cleanup_when_keyring_delete_fails(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def fail_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)
        raise OSError("Simulated keyring deletion failure")

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        fail_delete,
    )

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely delete account credentials",
    ):
        MainContent()

    assert deleted_keys == [key]
    assert journal.all() == (key,)

def test_main_content_preserves_credentials_when_account_storage_is_corrupt(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(AccountStorageError):
        MainContent()

    assert deleted_keys == []
    assert journal.all() == (key,)

def test_main_content_does_not_delete_credentials_when_cleanup_journal_is_corrupt(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.pending_credential_cleanup_file.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(ValueError):
        MainContent()

    assert deleted_keys == []
    assert (
        paths.pending_credential_cleanup_file.read_text(
            encoding="utf-8",
        )
        == "{invalid json"
    )

def test_main_content_preserves_credentials_for_existing_account(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    key = f"facebook:{account.id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == []
    assert account_repository.all() == (account,)
    assert journal.all() == ()


def test_main_content_wires_instagram_conversion_cleanup(qtbot) -> None:
    from socialflow.modules.accounts.services.update_account_with_instagram_cleanup import (
        UpdateAccountWithInstagramCleanup,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.accounts_page._update_account_with_instagram_cleanup,
        UpdateAccountWithInstagramCleanup,
    )


def test_main_content_wires_shared_revision_tracking_store(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        content.instagram_connection_verifier._credential_store
        is shared_store
    )

    for provider in ("wordpress", "facebook", "instagram"):
        save_service = getattr(
            page,
            f"_save_{provider}_credentials",
        )
        get_service = getattr(
            page,
            f"_get_{provider}_credentials",
        )
        delete_service = getattr(
            page,
            f"_delete_{provider}_credentials",
        )

        assert save_service is not None
        assert get_service is not None
        assert delete_service is not None

        assert (
            get_service._credential_store
            is shared_store
        )
        assert (
            delete_service._credential_store
            is shared_store
        )

        guarded_store = save_service._credential_store

        assert guarded_store is not shared_store
        assert (
            guarded_store._credential_store
            is shared_store
        )


def test_main_content_wires_verification_credential_revision_provider(
    qtbot,
) -> None:
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )


def test_main_content_wires_shared_credential_revision_bridge(
    qtbot,
) -> None:
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    try:
        assert bridge._credential_store is shared_store

        assert bridge.thread() == page.thread()

        assert not bridge._closed

        assert any(
            listener is bridge._listener
            for listener in shared_store._listeners
        )

        assert page._credential_revision_provider == (
            shared_store.stable_revision
        )

        assert page._verification._credential_revision_provider == (
            shared_store.stable_revision
        )

    finally:
        bridge.close()


@pytest.mark.parametrize(
    "shutdown_scenario",
    [
        "explicit_shutdown",
        "repeated_shutdown",
        "page_close",
        "shutdown_ordering",
    ],
)
def test_main_content_closes_credential_revision_bridge(qtbot, monkeypatch, shutdown_scenario):
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    try:
        assert bridge._credential_store is shared_store

        assert not bridge._closed

        assert any(
            listener is bridge._listener
            for listener in shared_store._listeners
        )

        def assert_bridge_closed():
            assert bridge._closed

            assert not any(
                listener is bridge._listener
                for listener in shared_store._listeners
            )

        if shutdown_scenario == "explicit_shutdown":
            page.shutdown()

        elif shutdown_scenario == "repeated_shutdown":
            page.shutdown()
            assert_bridge_closed()

            page.shutdown()

        elif shutdown_scenario == "page_close":
            assert page.close()

        elif shutdown_scenario == "shutdown_ordering":
            controllers = (
                page._verification_controller,
                page._facebook_verification_controller,
                page._instagram_verification_controller,
                page._facebook_discovery_controller,
            )

            assert all(
                controller is not None
                for controller in controllers
            )

            shutdown_calls = []

            for controller in controllers:
                original_shutdown = controller.shutdown

                def observe_shutdown(
                    shutdown_callback=original_shutdown,
                ):
                    shutdown_calls.append(
                        (
                            bridge._closed,
                            not any(
                                listener is bridge._listener
                                for listener in shared_store._listeners
                            ),
                        )
                    )

                    shutdown_callback()

                monkeypatch.setattr(
                    controller,
                    "shutdown",
                    Mock(side_effect=observe_shutdown),
                )

            page.shutdown()

            assert shutdown_calls == [
                (True, True),
                (True, True),
                (True, True),
                (True, True),
            ]

        else:
            raise AssertionError(shutdown_scenario)

        assert_bridge_closed()

    finally:
        # Keep the RED regression isolated even when
        # production shutdown does not close the bridge.
        bridge.close()


@pytest.mark.parametrize(
    "mutation_thread",
    ["gui", "background"],
)
@pytest.mark.parametrize(
    "operation",
    ["save", "delete"],
)
@pytest.mark.parametrize(
    "relationship",
    ["same_key", "unrelated_key"],
)
def test_main_content_delivers_credential_revision_events(
    qtbot,
    monkeypatch,
    mutation_thread,
    operation,
    relationship,
):
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    from threading import Thread

    from PySide6.QtCore import QThread

    from tests.application.test_revision_tracking_credential_store import (
        InMemoryCredentialStore,
    )

    try:
        assert bridge._credential_store is shared_store

        # Replace only the underlying keyring backend.
        # Keep the actual production tracker and bridge.
        backend = InMemoryCredentialStore()

        monkeypatch.setattr(
            shared_store,
            "_credential_store",
            backend,
        )

        key = "wordpress:revision-event-account:application_password"
        other_key = "wordpress:other-event-account:application_password"

        shared_store.save(key, "original-test-secret")
        shared_store.save(other_key, "unrelated-test-secret")

        # Deliver initial setup events before binding feedback.
        qtbot.waitUntil(
            lambda: shared_store.stable_revision(key) == 1
            and shared_store.stable_revision(other_key) == 1,
            timeout=1000,
        )

        from PySide6.QtCore import QCoreApplication

        QCoreApplication.processEvents()

        status = page.account_status

        status.show_success_message("Verification succeeded.")

        original_revision = shared_store.stable_revision(key)

        assert original_revision == 1

        presentation_id = status.bind_verification_context(
            key,
            original_revision,
        )

        assert presentation_id is not None

        original_context = status.verification_context
        original_text = status.text()
        original_status = status.property("status")

        received_events = []
        handling_threads = []

        coordinator = page._verification

        original_handler = (
            coordinator.handle_credential_revision_changed
        )

        def observe_handler(event_key, event_revision):
            received_events.append(
                (event_key, event_revision)
            )

            handling_threads.append(
                QThread.currentThread()
            )

            original_handler(
                event_key,
                event_revision,
            )

        monkeypatch.setattr(
            coordinator,
            "handle_credential_revision_changed",
            observe_handler,
        )

        mutation_key = (
            key
            if relationship == "same_key"
            else other_key
        )

        previous_revision = (
            shared_store.stable_revision(mutation_key)
        )

        assert previous_revision == 1

        worker_errors = []

        def mutate():
            try:
                if operation == "save":
                    shared_store.save(
                        mutation_key,
                        "replacement-test-secret",
                    )

                elif operation == "delete":
                    shared_store.delete(mutation_key)

                else:
                    raise AssertionError(operation)

            except BaseException as error:
                worker_errors.append(error)

        # Observe actual bridge delivery independently
        # of the missing production forwarding connection.
        bridge_events = []

        bridge.revision_changed.connect(
            lambda event_key, event_revision:
                bridge_events.append(
                    (event_key, event_revision)
                )
        )

        if mutation_thread == "gui":
            mutate()

        elif mutation_thread == "background":
            worker = Thread(
                target=mutate,
                daemon=True,
            )

            worker.start()
            worker.join(timeout=5)

            assert not worker.is_alive()

        else:
            raise AssertionError(mutation_thread)

        assert not worker_errors

        expected_revision = previous_revision + 1

        assert (
            shared_store.stable_revision(mutation_key)
            == expected_revision
        )

        qtbot.waitUntil(
            lambda: len(bridge_events) >= 1,
            timeout=1000,
        )

        assert bridge_events == [
            (mutation_key, expected_revision),
        ]

        # The production page must forward the delivered
        # bridge event to the verification coordinator.
        assert received_events == [
            (mutation_key, expected_revision),
        ]

        assert handling_threads == [
            page.thread(),
        ]

        if relationship == "same_key":
            assert status.verification_context is None
            assert status.text() == ""
            assert status.property("status") == ""

        else:
            assert status.verification_context == original_context
            assert status.text() == original_text
            assert status.property("status") == original_status

        assert "original-test-secret" not in status.text()
        assert "replacement-test-secret" not in status.text()

    finally:
        page.shutdown()
        bridge.close()


@pytest.mark.parametrize(
    "failure_type",
    [RuntimeError, KeyboardInterrupt, SystemExit],
)
def test_main_content_closes_credential_bridge_on_constructor_failure(
    qtbot,
    monkeypatch,
    failure_type,
) -> None:
    """Failed AccountsPage construction must release its bridge."""
    assert qtbot is not None
    from importlib import import_module

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    main_content_module = import_module(
        "socialflow.ui.main_content"
    )

    captured_bridges = []
    unrelated_events = []

    def unrelated_listener(event_key, event_revision):
        unrelated_events.append((event_key, event_revision))

    failure = failure_type(
        "Test AccountsPage construction failure."
    )

    def fail_accounts_page(*_args, **kwargs):
        constructed_bridge = kwargs["credential_revision_bridge"]

        captured_bridges.append(constructed_bridge)

        assert isinstance(
            constructed_bridge,
            CredentialRevisionBridge,
        )

        constructed_store = constructed_bridge._credential_store

        assert isinstance(
            constructed_store,
            RevisionTrackingCredentialStore,
        )

        assert not constructed_bridge._closed

        assert any(
            listener is constructed_bridge._listener
            for listener in constructed_store._listeners
        )

        constructed_store.subscribe(unrelated_listener)

        raise failure

    monkeypatch.setattr(
        main_content_module,
        "AccountsPage",
        fail_accounts_page,
    )

    try:
        with pytest.raises(failure_type) as caught:
            MainContent()

        assert caught.value is failure

        assert len(captured_bridges) == 1

        bridge = captured_bridges[0]
        store = bridge._credential_store

        # Constructor failure must close the bridge.
        assert bridge._closed

        # The exact registered listener must be released.
        assert not any(
            listener is bridge._listener
            for listener in store._listeners
        )

        # Cleanup must not remove unrelated listeners.
        assert any(
            listener is unrelated_listener
            for listener in store._listeners
        )

    finally:
        for bridge in captured_bridges:
            bridge.close()

            bridge._credential_store.unsubscribe(
                unrelated_listener,
            )


def test_accounts_page_destruction_releases_credential_bridge(
    qtbot,
) -> None:
    """QObject destruction must release credential subscriptions."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid

    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    bridge = page._credential_revision_bridge
    store = bridge._credential_store

    listener = bridge._listener

    def unrelated_listener(_key, _revision):
        pass

    store.subscribe(unrelated_listener)

    try:
        assert isValid(page)
        assert isValid(bridge)
        assert not bridge._closed

        assert any(
            existing is listener
            for existing in store._listeners
        )

        # Destroy the actual QObject without calling shutdown()
        # or triggering its closeEvent().
        page.deleteLater()

        QCoreApplication.sendPostedEvents(
            page,
            QEvent.Type.DeferredDelete,
        )

        assert not isValid(page)

        # Destruction must release the exact registered listener.
        assert not any(
            existing is listener
            for existing in store._listeners
        )

        # Unrelated subscriptions must remain intact.
        assert any(
            existing is unrelated_listener
            for existing in store._listeners
        )

        # A surviving bridge must no longer accept events.
        if isValid(bridge):
            assert bridge._closed

    finally:
        if isValid(bridge):
            bridge.close()

        store.unsubscribe(listener)
        store.unsubscribe(unrelated_listener)


@pytest.mark.parametrize(
    "lifecycle",
    ["shutdown", "close", "destruction"],
)
def test_main_content_suppresses_pending_credential_events_on_shutdown(
    qtbot,
    monkeypatch,
    lifecycle,
) -> None:
    """Pending credential events must not survive page shutdown."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid

    from tests.application.test_revision_tracking_credential_store import (
        InMemoryCredentialStore,
    )

    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    bridge = page._credential_revision_bridge
    store = bridge._credential_store

    listener = bridge._listener

    monkeypatch.setattr(
        store,
        "_credential_store",
        InMemoryCredentialStore(),
    )

    bridge_events = []
    coordinator_events = []
    unrelated_events = []

    def observe_bridge(event_key, event_revision):
        bridge_events.append((event_key, event_revision))

    def observe_coordinator(event_key, event_revision):
        coordinator_events.append((event_key, event_revision))

    def unrelated_listener(event_key, event_revision):
        unrelated_events.append((event_key, event_revision))

    bridge.revision_changed.connect(observe_bridge)

    monkeypatch.setattr(
        page._verification,
        "handle_credential_revision_changed",
        observe_coordinator,
    )

    store.subscribe(unrelated_listener)

    key = "wordpress:test-account:application_password"

    try:
        assert not bridge._closed

        assert any(
            existing is listener
            for existing in store._listeners
        )

        # A real tracked mutation queues a bridge event.
        store.save(key, "test-credential")

        assert store.stable_revision(key) == 1
        assert unrelated_events == [(key, 1)]

        # The queued Qt event has not been delivered yet.
        assert bridge_events == []
        assert coordinator_events == []

        if lifecycle == "shutdown":
            page.shutdown()

        elif lifecycle == "close":
            page.close()

        elif lifecycle == "destruction":
            page.deleteLater()

            QCoreApplication.sendPostedEvents(
                page,
                QEvent.Type.DeferredDelete,
            )

            assert not isValid(page)

        assert bridge._closed

        assert not any(
            existing is listener
            for existing in store._listeners
        )

        assert any(
            existing is unrelated_listener
            for existing in store._listeners
        )

        # Explicitly deliver previously queued bridge calls.
        QCoreApplication.sendPostedEvents(
            bridge,
            QEvent.Type.MetaCall,
        )

        QCoreApplication.processEvents()

        assert bridge_events == []
        assert coordinator_events == []

        # Subsequent mutations must not reactivate the bridge.
        store.delete(key)

        assert store.stable_revision(key) == 2

        assert unrelated_events == [
            (key, 1),
            (key, 2),
        ]

        QCoreApplication.sendPostedEvents(
            bridge,
            QEvent.Type.MetaCall,
        )

        QCoreApplication.processEvents()

        assert bridge_events == []
        assert coordinator_events == []

    finally:
        if isValid(page):
            page.shutdown()

        if isValid(bridge):
            bridge.close()

        store.unsubscribe(listener)
        store.unsubscribe(unrelated_listener)


def test_main_content_wires_facebook_backed_instagram_publisher(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
        )
    )

    facebook = Account(
        name="Facebook Hosting Page",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Instagram Publishing Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    context = FacebookAssistedPublicationContext(
        facebook_account=facebook,
        receipt=receipt,
        image_path=tmp_path / "prepared.jpg",
    )

    provider = Mock(
        spec=FacebookBackedInstagramImageUrlProvider,
    )

    create_provider = Mock(return_value=provider)

    monkeypatch.setattr(
        content.instagram_image_provider_factory,
        "create_for_publication",
        create_provider,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    facebook_publisher = router.publisher_for_account(
        facebook,
    )

    instagram_publisher = (
        router.publisher_for_account_with_context(
            account=instagram,
            context=context,
        )
    )

    assert isinstance(
        instagram_publisher,
        InstagramPublisher,
    )

    assert instagram_publisher._image_url_provider is provider

    assert (
        instagram_publisher._credential_store
        is content.instagram_connection_verifier._credential_store
    )

    create_provider.assert_called_once_with(
        config=content.instagram_image_provider_config,
        account=facebook,
        receipt=receipt,
        credential_store=(
            content.facebook_connection_verifier._credential_store
        ),
        publishing_service=(
            facebook_publisher._publishing_service
        ),
        image_path=context.image_path,
    )

    provider.get_public_url.assert_not_called()


@pytest.mark.parametrize(
    "invalid_context",
    [
        None,
        object(),
        {},
        "invalid-context",
    ],
)
def test_main_content_rejects_invalid_facebook_publication_context(
    qtbot,
    monkeypatch,
    invalid_context: object,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
        )
    )

    instagram = Account(
        name="Instagram Publishing Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    create_provider = Mock()

    monkeypatch.setattr(
        content.instagram_image_provider_factory,
        "create_for_publication",
        create_provider,
    )

    router = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
        ._publisher_router
    )

    with pytest.raises(
        ValueError,
        match="Invalid Facebook-assisted publication context",
    ):
        router.publisher_for_account_with_context(
            account=instagram,
            context=invalid_context,
        )

    create_provider.assert_not_called()


@pytest.mark.parametrize(
    "provider_type, expected",
    [
        (InstagramImageProviderType.UNCONFIGURED, False),
        (InstagramImageProviderType.EXTERNAL_HOSTING, False),
        (InstagramImageProviderType.SELF_HOSTED, False),
        (InstagramImageProviderType.FACEBOOK_BACKED, True),
    ],
)
def test_main_content_synchronizes_facebook_assisted_publishing(
    qtbot,
    provider_type: InstagramImageProviderType,
    expected: bool,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )

    assert (
        publish_post.is_facebook_assisted_instagram_enabled()
        is expected
    )


def test_main_content_tracks_instagram_provider_configuration_changes(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    editor = content.posts_page.post_editor

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    editor.set_accounts((instagram,))
    editor.text_editor.setPlainText("Instagram content")
    editor.destination_selector._checkboxes[0].setChecked(True)

    assert publish_post.is_facebook_assisted_instagram_enabled()
    assert not editor.publish_button.isEnabled()

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    assert not publish_post.is_facebook_assisted_instagram_enabled()

    editor.text_editor.setPlainText("Updated Instagram content")

    assert editor.publish_button.isEnabled()
    assert editor.publishing_validation_label.isHidden()

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
        )
    )

    assert publish_post.is_facebook_assisted_instagram_enabled()

    editor.text_editor.setPlainText("Another Instagram update")

    assert not editor.publish_button.isEnabled()

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one Facebook Page."
    )

@pytest.mark.parametrize(
    ("provider_type", "expected_assisted_mode"),
    [
        (InstagramImageProviderType.UNCONFIGURED, False),
        (InstagramImageProviderType.EXTERNAL_HOSTING, False),
        (InstagramImageProviderType.SELF_HOSTED, False),
        (InstagramImageProviderType.FACEBOOK_BACKED, True),
    ],
)
def test_main_content_creates_unified_operation_snapshot(
    qtbot,
    provider_type: InstagramImageProviderType,
    expected_assisted_mode: bool,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=provider_type,
        )
    )

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    snapshot = publish_post._resolve_operation_snapshot()

    assert isinstance(
        snapshot,
        PublicationOperationSnapshot,
    )

    assert (
        snapshot.facebook_assisted_instagram
        is expected_assisted_mode
    )

    assert (
        snapshot.publisher_router
        is not publish_post._publisher_router
    )

    second_snapshot = publish_post._resolve_operation_snapshot()

    assert second_snapshot is not snapshot

    assert (
        second_snapshot.publisher_router
        is not snapshot.publisher_router
    )

    assert (
        second_snapshot.facebook_assisted_instagram
        is expected_assisted_mode
    )


def test_main_content_operation_snapshot_preserves_configuration(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
        )
    )

    assisted_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    regular_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    assert assisted_snapshot.facebook_assisted_instagram is True
    assert regular_snapshot.facebook_assisted_instagram is False

    assert (
        assisted_snapshot.publisher_router
        is not regular_snapshot.publisher_router
    )

    assert (
        assisted_snapshot.publisher_router
        is not publish_post._publisher_router
    )

    assert (
        regular_snapshot.publisher_router
        is not publish_post._publisher_router
    )


@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_main_content_snapshot_preserves_regular_provider_factory(
    qtbot,
    provider_type: InstagramImageProviderType,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    original_config = InstagramImageProviderConfig(
        provider_type=provider_type,
    )

    original_provider = Mock(
        spec=InstagramImageUrlProvider,
    )

    original_factory = Mock(
        spec=InstagramImageProviderFactory,
    )

    original_factory.create.return_value = original_provider

    content.instagram_image_provider_config = original_config
    content.instagram_image_provider_factory = original_factory

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    original_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    original_factory.create.assert_not_called()

    replacement_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.UNCONFIGURED,
    )

    replacement_factory = Mock(
        spec=InstagramImageProviderFactory,
    )

    content.instagram_image_provider_config = replacement_config
    content.instagram_image_provider_factory = replacement_factory

    replacement_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    original_publisher = (
        original_snapshot.publisher_router.publisher_for_account(
            instagram,
        )
    )

    replacement_publisher = (
        replacement_snapshot.publisher_router.publisher_for_account(
            instagram,
        )
    )

    assert isinstance(
        original_publisher,
        InstagramPublisher,
    )

    assert isinstance(
        replacement_publisher,
        InstagramPublisher,
    )

    assert (
        original_publisher._image_url_provider
        is original_provider
    )

    assert replacement_publisher._image_url_provider is None

    original_factory.create.assert_called_once_with(
        original_config,
    )

    replacement_factory.create.assert_not_called()

    original_factory.create_for_publication.assert_not_called()
    replacement_factory.create_for_publication.assert_not_called()

    original_provider.get_public_url.assert_not_called()

    assert original_snapshot.facebook_assisted_instagram is False
    assert replacement_snapshot.facebook_assisted_instagram is False


def test_main_content_snapshot_preserves_facebook_provider_factory(
    qtbot,
    tmp_path: Path,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    original_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    original_provider = Mock(
        spec=FacebookBackedInstagramImageUrlProvider,
    )

    original_factory = Mock(
        spec=InstagramImageProviderFactory,
    )

    original_factory.create_for_publication.return_value = (
        original_provider
    )

    content.instagram_image_provider_config = original_config
    content.instagram_image_provider_factory = original_factory

    publish_post = (
        content.posts_page
        ._publishing._publishing_controller
        ._publish_post
    )

    original_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    original_factory.create_for_publication.assert_not_called()

    replacement_factory = Mock(
        spec=InstagramImageProviderFactory,
    )

    content.instagram_image_provider_config = (
        InstagramImageProviderConfig(
            provider_type=InstagramImageProviderType.UNCONFIGURED,
        )
    )

    content.instagram_image_provider_factory = replacement_factory

    replacement_snapshot = (
        publish_post._resolve_operation_snapshot()
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    context = FacebookAssistedPublicationContext(
        facebook_account=facebook,
        receipt=receipt,
        image_path=tmp_path / "prepared.jpg",
    )

    instagram_publisher = (
        original_snapshot.publisher_router
        .publisher_for_account_with_context(
            account=instagram,
            context=context,
        )
    )

    facebook_publisher = (
        original_snapshot.publisher_router.publisher_for_account(
            facebook,
        )
    )

    assert isinstance(
        instagram_publisher,
        InstagramPublisher,
    )

    assert (
        instagram_publisher._image_url_provider
        is original_provider
    )

    original_factory.create_for_publication.assert_called_once_with(
        config=original_config,
        account=facebook,
        receipt=receipt,
        credential_store=facebook_publisher._credential_store,
        publishing_service=facebook_publisher._publishing_service,
        image_path=context.image_path,
    )

    replacement_publisher = (
        replacement_snapshot.publisher_router.publisher_for_account(
            instagram,
        )
    )

    assert replacement_publisher._image_url_provider is None

    original_factory.create.assert_not_called()

    replacement_factory.create.assert_not_called()
    replacement_factory.create_for_publication.assert_not_called()

    original_provider.get_public_url.assert_not_called()

    assert original_snapshot.facebook_assisted_instagram is True
    assert replacement_snapshot.facebook_assisted_instagram is False

@pytest.mark.parametrize(
    "existing_identity_token",
    [None, "existing-identity-token"],
)
@pytest.mark.parametrize(
    "pending_cleanup",
    [True, False],
)
def test_main_content_migrates_instagram_credentials_on_startup(
    qtbot,
    monkeypatch,
    existing_identity_token,
    pending_cleanup: bool,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )

    secrets = {
        legacy_key: "legacy-token",
    }

    if existing_identity_token is not None:
        secrets[identity_key] = existing_identity_token

    if pending_cleanup:
        journal.add(legacy_key)

    def get_secret(_store, key: str):
        assert journal.all() == ()
        return secrets.get(key)

    def save_secret(_store, key: str, secret: str) -> None:
        assert journal.all() == ()
        secrets[key] = secret

    def delete_secret(_store, key: str) -> None:
        secrets.pop(key, None)

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", get_secret)
    monkeypatch.setattr(f"{store_path}.save", save_secret)
    monkeypatch.setattr(f"{store_path}.delete", delete_secret)

    content = MainContent()
    qtbot.addWidget(content)

    expected_token = existing_identity_token or "legacy-token"

    assert secrets == {
        identity_key: expected_token,
    }
    assert repository.all() == (account,)
    assert journal.all() == ()

    # Repeated startup must preserve the migrated credential.
    second_content = MainContent()
    qtbot.addWidget(second_content)

    assert secrets == {
        identity_key: expected_token,
    }
    assert repository.all() == (account,)


@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
    ],
)
def test_main_content_skips_incomplete_instagram_migration(
    qtbot,
    monkeypatch,
    config,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Incomplete Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=config,
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    credential_get = Mock(return_value="legacy-token")
    credential_save = Mock()
    credential_delete = Mock()

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", credential_get)
    monkeypatch.setattr(f"{store_path}.save", credential_save)
    monkeypatch.setattr(f"{store_path}.delete", credential_delete)

    content = MainContent()
    qtbot.addWidget(content)

    credential_get.assert_not_called()
    credential_save.assert_not_called()
    credential_delete.assert_not_called()

    assert repository.all() == (account,)


def test_main_content_aborts_startup_when_instagram_migration_fails(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    secrets = {
        legacy_key: "legacy-token",
    }

    def get_secret(_store, key: str):
        return secrets.get(key)

    def fail_save(_store, key: str, secret: str) -> None:
        assert key == identity_key
        assert secret == "legacy-token"
        raise OSError("Simulated keyring save failure")

    credential_delete = Mock()

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", get_secret)
    monkeypatch.setattr(f"{store_path}.save", fail_save)
    monkeypatch.setattr(f"{store_path}.delete", credential_delete)

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely migrate Instagram credentials",
    ):
        MainContent()

    credential_delete.assert_not_called()

    assert secrets == {
        legacy_key: "legacy-token",
    }
    assert repository.all() == (account,)

@pytest.mark.parametrize(
    "invalid_content",
    (
        "{invalid json",
        "{}",
        "[null]",
        '[{"account": null}]',
        '[{"account": {}, "post": {}}]',
    ),
)
def test_main_content_reports_corrupted_publication_history(
    qtbot,
    invalid_content: str,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.publications_file.write_text(
        invalid_content,
        encoding="utf-8",
    )

    original_history = paths.publications_file.read_bytes()
    original_accounts = paths.accounts_file.read_bytes()

    with pytest.raises(
        RuntimeError,
        match="Could not load publication history",
    ) as captured:
        MainContent()

    assert isinstance(
        captured.value.__cause__,
        ValueError,
    )

    assert (
        paths.publications_file.read_bytes()
        == original_history
    )

    assert (
        paths.accounts_file.read_bytes()
        == original_accounts
    )

    assert not list(
        paths.publications_file.parent.glob(
            ".publications_*.tmp"
        )
    )

def test_main_content_reports_publication_history_io_failure(
    qtbot,
    monkeypatch,
) -> None:
    from socialflow.modules.posts.repositories.json_publication_repository import (
        JsonPublicationRepository,
    )

    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.publications_file.write_text(
        "[]",
        encoding="utf-8",
    )

    original_history = paths.publications_file.read_bytes()
    original_accounts = paths.accounts_file.read_bytes()

    failure = PermissionError(
        "Simulated publication history access failure"
    )

    def fail_migration(_self):
        raise failure

    monkeypatch.setattr(
        JsonPublicationRepository,
        "migrate_legacy_records",
        fail_migration,
    )

    with pytest.raises(
        RuntimeError,
        match="Could not load publication history",
    ) as captured:
        MainContent()

    assert captured.value.__cause__ is failure

    assert (
        paths.publications_file.read_bytes()
        == original_history
    )

    assert (
        paths.accounts_file.read_bytes()
        == original_accounts
    )

    assert not list(
        paths.publications_file.parent.glob(
            ".publications_*.tmp"
        )
    )