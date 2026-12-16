"""MainContent publishing tests."""

import pytest
from unittest.mock import Mock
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
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.posts.services.unconfigured_publisher import (
    UnconfiguredPublisher,
)
from socialflow.ui.main_content import MainContent
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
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

from tests.ui.main_content_fixtures import (
    isolate_socialflow_data as isolate_socialflow_data,
)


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
