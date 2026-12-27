"""PostsPage retry tests."""

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
import pytest
from PySide6.QtGui import QTextCursor
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.tag import Tag
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.posts_page import PostsPage
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.models.publish_request import PublishRequest
from unittest.mock import Mock
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from tests.modules.posts.views.posts_page_helpers import (
    FailOncePublisher,
    FailingPublisher,
    InMemoryAccountRepository,
    PublishButtonStateRecordingPublisher,
    RecordingPublisher,
    create_list_recent_publications,
    create_posts_page,
    create_publication_id_generator,
    create_tag_services,
)


def test_posts_page_allows_retry_after_failed_publish(qtbot) -> None:
    """A failed publication must not block another attempt."""
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    publisher = FailingPublisher()
    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Publishing retry test"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    for attempt in range(2):
        with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
        ):
            page.post_editor.publish_button.click()

        assert page.publish_status.text() == (
            "Main Facebook — Failed: Publishing failed. Please check the details."
        )
        assert page.publish_status.property("status") == "error"
        assert page.post_editor.publish_button.isEnabled()
        assert not page.publishing_is_running

    assert publisher.publish_count == 2


def test_posts_page_stores_original_request_and_results(qtbot) -> None:
    """Preserve publishing state for a subsequent selective retry."""
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    facebook_publisher = RecordingPublisher()
    wordpress_publisher = FailingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Selective retry state test"
    )
    page.post_editor.title_editor.setText(
        "WordPress Test Title"
    )

    for checkbox in page.post_editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    request = page._publishing._last_publish_request
    results = page._publishing._last_publish_results

    assert request is not None
    assert request.post.text == "Selective retry state test"
    assert request.accounts == (facebook, wordpress)

    assert len(results) == 2
    assert results[0].account == facebook
    assert results[0].succeeded

    assert results[1].account == wordpress
    assert not results[1].succeeded

    assert len(facebook_publisher.published_posts) == 1
    assert wordpress_publisher.publish_count == 1


def test_posts_page_builds_retry_for_failed_accounts(qtbot) -> None:
    """Only failed accounts should appear in the retry request."""
    page = create_posts_page()
    qtbot.addWidget(page)

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    original_request = PublishRequest(
        post=Post(
            text="Selective retry test",
            language=Language.ENGLISH,
        ),
        accounts=(facebook, wordpress),
    )

    page._publishing._last_publish_request = original_request
    page._publishing._last_publish_results = (
        PublishResult(account=facebook, succeeded=True),
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=PublishingError("WordPress publishing failed."),
        ),
    )

    retry_request = page._publishing.build_failed_retry_request()

    assert retry_request is not None
    assert retry_request.post is original_request.post
    assert retry_request.accounts == (wordpress,)


def test_retry_failed_button_is_initially_disabled(qtbot) -> None:
    """Retry must be unavailable before publishing."""
    page = create_posts_page()
    qtbot.addWidget(page)

    assert not page.retry_failed_button.isEnabled()


def test_retry_remains_disabled_when_all_accounts_succeed(qtbot) -> None:
    """Successful publishing must not create a retry request."""
    page = create_posts_page()
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Successful publication without retry"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    assert len(page._publishing._last_publish_results) == 1
    assert page._publishing._last_publish_results[0].succeeded

    assert page._publishing.build_failed_retry_request() is None
    assert not page.retry_failed_button.isEnabled()
    assert not page.publishing_is_running


def test_retry_is_blocked_while_publishing_is_running(qtbot) -> None:
    """Retry must not start another operation during active publishing."""
    repository = InMemoryAccountRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    publisher = PublishButtonStateRecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Retry concurrency protection test"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    try:
        with qtbot.waitSignal(page.publishing_finished, timeout=5000):
            page.post_editor.publish_button.click()

            assert publisher.started.wait(timeout=2)
            assert page.publishing_is_running
            assert not page.retry_failed_button.isEnabled()

            # Invoke the retry handler directly to verify its guard.
            page._publishing.retry_failed()

            assert publisher.publish_count == 1
            assert page.publishing_is_running

            publisher.release.set()
    finally:
        publisher.release.set()
        page.shutdown()

    assert publisher.publish_count == 1
    assert not page.publishing_is_running
    assert not page.retry_failed_button.isEnabled()


def test_retry_failed_publishes_only_failed_accounts(qtbot) -> None:
    """Retry must not republish accounts that already succeeded."""
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    facebook_publisher = RecordingPublisher()
    wordpress_publisher = FailingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.post_editor.text_editor.setPlainText(
        "Selective retry integration test"
    )
    page.post_editor.title_editor.setText(
        "WordPress Test Title"
    )

    for checkbox in page.post_editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    # First attempt: Facebook succeeds, WordPress fails.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    assert len(facebook_publisher.published_posts) == 1
    assert wordpress_publisher.publish_count == 1
    assert page.retry_failed_button.isEnabled()

    # Second attempt: retry only WordPress.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.retry_failed_button.click()

    assert len(facebook_publisher.published_posts) == 1
    assert wordpress_publisher.publish_count == 2

    assert page._publishing._last_publish_request is not None
    assert page._publishing._last_publish_request.accounts == (wordpress,)

    assert page.retry_failed_button.isEnabled()
    assert not page.publishing_is_running

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.WARNING, 'Publishing partially completed'),
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.ERROR, 'Publishing failed'),
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_retry_success_disables_retry_button(qtbot) -> None:
    """A successful retry must not leave failed accounts to retry."""
    repository = InMemoryAccountRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    publisher = FailOncePublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.post_editor.text_editor.setPlainText(
        "Retry recovery test"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    # First attempt fails.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    assert publisher.publish_count == 1
    assert page.retry_failed_button.isEnabled()
    assert not page._publishing._last_publish_results[0].succeeded

    # Retry succeeds.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.retry_failed_button.click()

    assert publisher.publish_count == 2
    assert page._publishing._last_publish_results[0].succeeded
    assert not page.retry_failed_button.isEnabled()
    assert page._publishing.build_failed_retry_request() is None
    assert not page.publishing_is_running

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.ERROR, 'Publishing failed'),
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.SUCCESS, 'Publishing completed'),
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_selective_retry_recovers_failed_account_without_republishing_successful_account(
    qtbot,
) -> None:
    """Retry only the failed account and finish with no remaining failures."""
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    facebook_publisher = RecordingPublisher()
    wordpress_publisher = FailOncePublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Multi-account retry recovery test"
    )
    page.post_editor.title_editor.setText(
        "WordPress Test Title"
    )

    for checkbox in page.post_editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    # First attempt: Facebook succeeds, WordPress fails.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    assert len(facebook_publisher.published_posts) == 1
    assert wordpress_publisher.publish_count == 1

    assert len(page._publishing._last_publish_results) == 2
    assert page._publishing._last_publish_results[0].account == facebook
    assert page._publishing._last_publish_results[0].succeeded
    assert page._publishing._last_publish_results[1].account == wordpress
    assert not page._publishing._last_publish_results[1].succeeded

    assert page.retry_failed_button.isEnabled()

    retry_request = page._publishing.build_failed_retry_request()
    assert retry_request is not None
    assert retry_request.accounts == (wordpress,)

    # Second attempt: only WordPress is retried and succeeds.
    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.retry_failed_button.click()

    assert len(facebook_publisher.published_posts) == 1
    assert wordpress_publisher.publish_count == 2

    assert page._publishing._last_publish_request is not None
    assert page._publishing._last_publish_request.accounts == (wordpress,)

    assert len(page._publishing._last_publish_results) == 1
    assert page._publishing._last_publish_results[0].account == wordpress
    assert page._publishing._last_publish_results[0].succeeded

    assert page._publishing.build_failed_retry_request() is None
    assert not page.retry_failed_button.isEnabled()
    assert not page.publishing_is_running
    assert page.post_editor.publish_button.isEnabled()


def test_editing_post_text_invalidates_retry(qtbot) -> None:
    """Editing the draft must discard the previous retry request."""
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    page._publishing._last_publish_request = PublishRequest(
        post=Post(
            text="Original text",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )
    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )
    page.retry_failed_button.setEnabled(True)

    page.post_editor.text_editor.setPlainText("Edited text")

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()


def test_changing_wordpress_title_invalidates_retry(qtbot) -> None:
    """Editing the WordPress title must discard previous retry state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    page._publishing._last_publish_request = PublishRequest(
        post=Post(
            text="Original text",
            language=Language.ENGLISH,
            title="Original WordPress Title",
        ),
        accounts=(account,),
    )
    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )
    page.retry_failed_button.setEnabled(True)

    page.post_editor.title_editor.setText(
        "Updated WordPress Title"
    )

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()


def test_changing_post_language_invalidates_retry(qtbot) -> None:
    """Changing the selected language must discard retry state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    page._publishing._last_publish_request = PublishRequest(
        post=Post(
            text="Original text",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )
    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )
    page.retry_failed_button.setEnabled(True)

    selector = page.post_editor.language_controls.selector
    original_index = selector.currentIndex()

    new_index = next(
        index
        for index in range(selector.count())
        if index != original_index
    )
    selector.setCurrentIndex(new_index)

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()


def test_changing_post_images_invalidates_retry(qtbot, tmp_path) -> None:
    """Changing image attachments must discard retry state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    page._publishing._last_publish_request = PublishRequest(
        post=Post(
            text="Original text",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )
    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )
    page.retry_failed_button.setEnabled(True)

    image_path = tmp_path / "example.png"
    image_path.write_bytes(b"\x89PNG\r\n\x1a\n")

    page.post_editor.image_selector.set_selected_images(
        (
            ImageAttachment(path=image_path),
        )
    )

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()


def test_changing_post_tags_invalidates_retry(qtbot) -> None:
    """Changing selected tags must discard retry state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    page._publishing._last_publish_request = PublishRequest(
        post=Post(
            text="Original text",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )
    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )
    page.retry_failed_button.setEnabled(True)

    page.post_editor.tag_selector.set_selected_tags(
        (Tag(name="SocialFlow"),)
    )

    assert page.post_editor.tag_selector.selected_tags() == (
        Tag(name="SocialFlow"),
    )
    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()


def test_new_publishing_operation_clears_previous_retry_state(
    qtbot,
) -> None:
    """Starting a new operation must invalidate the previous retry action."""
    from unittest.mock import Mock

    page = create_posts_page()
    qtbot.addWidget(page)

    previous_request = Mock()
    previous_result = Mock()
    previous_result.succeeded = False

    page._publishing._last_publish_request = previous_request
    page._publishing._last_publish_results = (previous_result,)
    page.retry_failed_button.setEnabled(True)

    assert page.retry_failed_button.isEnabled()

    new_request = Mock()
    new_request.accounts = (Mock(),)

    page._publishing._publishing_controller.start = Mock()

    try:
        page._publishing.start(new_request)

        assert not page.retry_failed_button.isEnabled()
        assert page._publishing._publishing_completed == 0
        assert page._publishing._publishing_total == 1

        page._publishing._publishing_controller.start.assert_called_once_with(
            new_request
        )
    finally:
        page.shutdown()


def test_new_request_replaces_retry_context_before_wordpress_preparation(
    qtbot,
    monkeypatch,
) -> None:
    """A fresh request replaces stale retry data before preparation begins."""
    page = create_posts_page()
    qtbot.addWidget(page)

    previous_request = Mock()
    previous_result = Mock()

    new_request = Mock()

    page._publishing._last_publish_request = previous_request
    page._publishing._last_publish_results = (previous_result,)
    page.retry_failed_button.setEnabled(True)

    observed_state = []

    def capture_preparation(request):
        observed_state.append(
            (
                request,
                page._publishing._last_publish_request,
                page._publishing._last_publish_results,
            )
        )

    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        capture_preparation,
    )

    try:
        page._publishing.publish(new_request)

        assert observed_state == [
            (new_request, new_request, ()),
        ]
        assert page._publishing._last_publish_request is new_request
        assert page._publishing._last_publish_results == ()
    finally:
        page.shutdown()


def test_busy_workflow_preserves_existing_retry_context(
    qtbot,
    monkeypatch,
) -> None:
    """A request rejected during active preparation must not replace state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    existing_request = Mock()
    existing_result = Mock()
    rejected_request = Mock()

    page._publishing._last_publish_request = existing_request
    page._publishing._last_publish_results = (existing_result,)

    preparation = Mock()

    monkeypatch.setattr(
        page._publishing,
        "is_busy",
        lambda: True,
    )
    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        preparation,
    )

    try:
        page._publishing.publish(rejected_request)

        assert page._publishing._last_publish_request is existing_request
        assert page._publishing._last_publish_results == (existing_result,)
        preparation.assert_not_called()
    finally:
        page.shutdown()


def test_retry_replaces_active_context_before_wordpress_preparation(
    qtbot,
    monkeypatch,
) -> None:
    """Retry preparation receives the new active request, not the old one."""
    page = create_posts_page()
    qtbot.addWidget(page)

    previous_request = Mock()
    previous_result = Mock()
    retry_request = Mock()

    page._publishing._last_publish_request = previous_request
    page._publishing._last_publish_results = (previous_result,)

    observed_state = []

    def capture_preparation(request):
        observed_state.append(
            (
                request,
                page._publishing._last_publish_request,
                page._publishing._last_publish_results,
            )
        )

    monkeypatch.setattr(
        page._publishing,
        "build_failed_retry_request",
        lambda: retry_request,
    )
    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        capture_preparation,
    )

    try:
        page._publishing.retry_failed()

        assert observed_state == [
            (retry_request, retry_request, ()),
        ]
        assert page._publishing._last_publish_request is retry_request
        assert page._publishing._last_publish_results == ()
    finally:
        page.shutdown()


def test_retry_without_failed_accounts_preserves_existing_context(
    qtbot,
    monkeypatch,
) -> None:
    """An unavailable retry must not start preparation or alter state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    previous_request = Mock()
    previous_result = Mock()

    page._publishing._last_publish_request = previous_request
    page._publishing._last_publish_results = (previous_result,)

    preparation = Mock()

    monkeypatch.setattr(
        page._publishing,
        "build_failed_retry_request",
        lambda: None,
    )
    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        preparation,
    )

    try:
        page._publishing.retry_failed()

        assert page._publishing._last_publish_request is previous_request
        assert page._publishing._last_publish_results == (previous_result,)
        preparation.assert_not_called()
    finally:
        page.shutdown()


def test_pending_wordpress_preparation_blocks_new_publish_request(
    qtbot,
    monkeypatch,
) -> None:
    """An active preparation request cannot be replaced by another publish."""
    page = create_posts_page()
    qtbot.addWidget(page)

    pending_request = Mock()
    replacement_request = Mock()

    page._wordpress_tag_preparation._pending_publish_request = pending_request
    page._publishing._last_publish_request = pending_request
    page._publishing._last_publish_results = ()

    preparation = Mock()
    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        preparation,
    )

    try:
        assert page._publishing.is_busy()

        page._publishing.publish(replacement_request)

        assert page._wordpress_tag_preparation._pending_publish_request is pending_request
        assert page._publishing._last_publish_request is pending_request
        assert page._publishing._last_publish_results == ()

        preparation.assert_not_called()
    finally:
        page.shutdown()


def test_cancelled_wordpress_preparation_cannot_resume_publishing(
    qtbot,
    monkeypatch,
) -> None:
    """A late preparation-finished callback cannot publish a cancelled request."""
    page = create_posts_page()
    qtbot.addWidget(page)

    pending_request = Mock()
    pending_account = Mock()

    page._wordpress_tag_preparation._pending_publish_request = pending_request
    page._wordpress_tag_preparation._pending_wordpress_accounts = [pending_account]
    page._wordpress_tag_preparation._preparing_wordpress_account = pending_account

    start_publishing = Mock()
    monkeypatch.setattr(
        page._publishing,
        "start",
        start_publishing,
    )

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._pending_wordpress_accounts == []
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None

        # Simulate the preparation worker's completion arriving
        # after the user has cancelled the operation.
        page._wordpress_tag_preparation._on_wordpress_tag_preparation_finished()

        start_publishing.assert_not_called()
        assert page._wordpress_tag_preparation._pending_publish_request is None
    finally:
        page.shutdown()


def test_cancelled_wordpress_preparation_restores_page_state(
    qtbot,
    monkeypatch,
) -> None:
    """Cancellation clears preparation state and restores publishing controls."""
    page = create_posts_page()
    qtbot.addWidget(page)

    pending_request = Mock()
    pending_account = Mock()

    page._wordpress_tag_preparation._pending_publish_request = pending_request
    page._wordpress_tag_preparation._pending_wordpress_accounts = [pending_account]
    page._wordpress_tag_preparation._approved_wordpress_tag_plans["previous"] = Mock()
    page._wordpress_tag_preparation._preparing_wordpress_account = pending_account

    page._wordpress_tag_preparation._wordpress_tag_creation_completed = True
    page._wordpress_tag_preparation._wordpress_tag_creation_failed = True

    editor = page.post_editor
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Publishing cancellation test")

    assert editor.publish_button.isEnabled()

    editor.set_publishing_busy(True)
    page.retry_failed_button.setEnabled(False)

    assert not editor.publish_button.isEnabled()

    monkeypatch.setattr(
        page._publishing,
        "build_failed_retry_request",
        lambda: None,
    )

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._pending_wordpress_accounts == []
        assert page._wordpress_tag_preparation._approved_wordpress_tag_plans == {}
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None

        assert not page._wordpress_tag_preparation._wordpress_tag_creation_completed
        assert not page._wordpress_tag_preparation._wordpress_tag_creation_failed

        assert page.post_editor.publish_button.isEnabled()
        assert not page.retry_failed_button.isEnabled()
    finally:
        page.shutdown()


def test_fresh_request_is_accepted_after_cancelled_wordpress_preparation(
    qtbot,
    monkeypatch,
) -> None:
    """Cancellation allows a new request to replace the previous context."""
    page = create_posts_page()
    qtbot.addWidget(page)

    cancelled_request = Mock()
    fresh_request = Mock()

    page._wordpress_tag_preparation._pending_publish_request = cancelled_request
    page._publishing._last_publish_request = cancelled_request
    page._publishing._last_publish_results = (Mock(),)

    preparation = Mock()

    monkeypatch.setattr(
        page._wordpress_tag_preparation,
        "begin",
        preparation,
    )
    monkeypatch.setattr(
        page._publishing,
        "build_failed_retry_request",
        lambda: None,
    )

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        assert not page._publishing.is_busy()

        # A delayed completion from the cancelled operation
        # must not restart publishing.
        page._wordpress_tag_preparation._on_wordpress_tag_preparation_finished()

        page._publishing.publish(fresh_request)

        assert page._publishing._last_publish_request is fresh_request
        assert page._publishing._last_publish_results == ()
        preparation.assert_called_once_with(fresh_request)
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    ("assisted", "facebook_succeeded", "expected_destinations"),
    [
        (True, True, ()),
        (True, False, ("instagram", "facebook")),
        (False, True, ("instagram",)),
        (False, False, ("instagram", "facebook")),
    ],
)
def test_posts_page_retry_respects_instagram_dependency(
    qtbot,
    tmp_path,
    assisted: bool,
    facebook_succeeded: bool,
    expected_destinations: tuple[str, ...],
) -> None:
    """Retry construction must respect the active publishing mode."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page.post_editor.set_facebook_assisted_instagram_enabled(
            assisted
        )

        facebook = Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )

        instagram = Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        )

        image_path = tmp_path / "photo.jpg"
        image_path.touch()

        page._publishing._last_publish_request = PublishRequest(
            post=Post(
                text="Instagram retry integration test",
                language=Language.ENGLISH,
                images=(
                    ImageAttachment(path=image_path),
                ),
            ),
            accounts=(instagram, facebook),
        )

        page._publishing._last_publish_results = (
            PublishResult(
                account=facebook,
                succeeded=facebook_succeeded,
                error=(
                    None
                    if facebook_succeeded
                    else RuntimeError("Facebook publishing failed.")
                ),
            ),
            PublishResult(
                account=instagram,
                succeeded=False,
                error=RuntimeError("Instagram publishing failed."),
            ),
        )

        retry_request = page._publishing.build_failed_retry_request()

        if not expected_destinations:
            assert retry_request is None
            return

        assert retry_request is not None

        assert tuple(
            account.destination.value
            for account in retry_request.accounts
        ) == expected_destinations
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    ("assisted", "facebook_succeeded", "wordpress_succeeded"),
    [
        (True, True, True),
        (True, True, False),
        (True, False, True),
        (False, True, True),
    ],
)
def test_posts_page_displays_instagram_retry_restriction(
    qtbot,
    tmp_path,
    assisted: bool,
    facebook_succeeded: bool,
    wordpress_succeeded: bool,
) -> None:
    """Explain when Instagram cannot be included in a retry."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page.post_editor.set_facebook_assisted_instagram_enabled(
            assisted
        )

        facebook = Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )

        instagram = Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        )

        wordpress = Account(
            name="Main Website",
            destination=PublishingDestination.WORDPRESS,
        )

        image_path = tmp_path / "photo.jpg"
        image_path.touch()

        page._publishing._last_publish_request = PublishRequest(
            post=Post(
                text="Instagram retry feedback test",
                title="Publishing test",
                language=Language.ENGLISH,
                images=(
                    ImageAttachment(path=image_path),
                ),
            ),
            accounts=(facebook, instagram, wordpress),
        )

        results = tuple(
            PublishResult(
                account=account,
                succeeded=succeeded,
                error=(
                    None
                    if succeeded
                    else RuntimeError("Publishing failed.")
                ),
            )
            for account, succeeded in (
                (facebook, facebook_succeeded),
                (instagram, False),
                (wordpress, wordpress_succeeded),
            )
        )

        page._publishing._on_publish_results(results)

        instagram_blocked = assisted and facebook_succeeded

        expected_message = (
            "Instagram cannot be retried without an eligible "
            "Facebook photo publication."
        )

        assert (
            expected_message in page.publish_status.text()
        ) == instagram_blocked

        assert page.retry_failed_button.isEnabled() == (
            not instagram_blocked
            or not wordpress_succeeded
        )

        assert page._publishing._last_publish_results == results
    finally:
        page.shutdown()


@pytest.mark.parametrize("wordpress_succeeded", [True, False])
def test_posts_page_uncertain_instagram_retry_restriction(
    qtbot,
    tmp_path,
    wordpress_succeeded: bool,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page.post_editor.set_facebook_assisted_instagram_enabled(
            True
        )

        facebook = Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )

        instagram = Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        )

        wordpress = Account(
            name="Main Website",
            destination=PublishingDestination.WORDPRESS,
        )

        image_path = tmp_path / "photo.jpg"
        image_path.touch()

        page._publishing._last_publish_request = PublishRequest(
            post=Post(
                text="Uncertain Instagram publication test",
                title="Publishing test",
                language=Language.ENGLISH,
                images=(
                    ImageAttachment(path=image_path),
                ),
            ),
            accounts=(facebook, instagram, wordpress),
        )

        results = (
            PublishResult(
                account=facebook,
                succeeded=True,
            ),
            PublishResult(
                account=instagram,
                succeeded=False,
                error=PublicationOutcomeUnknownError(
                    "Instagram publication could not be confirmed."
                ),
            ),
            PublishResult(
                account=wordpress,
                succeeded=wordpress_succeeded,
                error=(
                    None
                    if wordpress_succeeded
                    else RuntimeError("WordPress publishing failed.")
                ),
            ),
        )

        page._publishing._on_publish_results(results)

        assert page._publishing._last_publish_results == results

        status = page.publish_status.text()

        assert "Main Facebook — Published" in status
        assert "Main Instagram — Unconfirmed" in status
        assert "avoid duplicate posts." in status

        assert (
            "Instagram cannot be retried without an eligible "
            "Facebook photo publication."
            not in status
        )

        assert page.retry_failed_button.isEnabled() == (
            not wordpress_succeeded
        )

        retry_request = page._publishing.build_failed_retry_request()

        if wordpress_succeeded:
            assert retry_request is None
        else:
            assert retry_request is not None
            assert retry_request.accounts == (wordpress,)
    finally:
        page.shutdown()

@pytest.mark.parametrize(
    "action_name",
    [
        "bold_action",
        "italic_action",
        "align_center_action",
        "bulleted_list_action",
    ],
)
def test_changing_rich_text_formatting_invalidates_retry(
    qtbot,
    action_name,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    editor = page.post_editor

    editor.text_editor.setPlainText("Original text")
    editor.destination_selector._checkboxes[0].setChecked(True)

    cursor = editor.text_editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    editor.text_editor.setTextCursor(cursor)

    request = editor.publish_request()
    account = request.accounts[0]

    page._publishing._last_publish_request = request

    page._publishing._last_publish_results = (
        PublishResult(
            account=account,
            succeeded=False,
            error=PublishingError("Publishing failed."),
        ),
    )

    page.retry_failed_button.setEnabled(True)

    action = getattr(
        editor.rich_text_toolbar,
        action_name,
    )

    action.trigger()

    assert editor.post_text() == "Original text"
    assert editor.post().rich_text is not None

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()

@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_language_appearance_change_preserves_retry(
    qtbot,
    mode: LanguageIdentificationMode,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        editor = page.post_editor

        editor.text_editor.setPlainText(
            "Today we are publishing important news."
        )

        editor.destination_selector._checkboxes[0].setChecked(
            True
        )

        request = editor.publish_request()
        account = request.accounts[0]

        results = (
            PublishResult(
                account=account,
                succeeded=False,
                error=PublishingError(
                    "Publishing failed."
                ),
            ),
        )

        page._publishing._last_publish_request = (
            request
        )

        page._publishing._last_publish_results = (
            results
        )

        page.retry_failed_button.setEnabled(True)

        editor.set_language_appearance_preferences(
            LanguageAppearancePreferences(
                mode=mode,
            )
        )

        assert editor.publish_request() == request

        assert (
            page._publishing._last_publish_request
            == request
        )

        assert (
            page._publishing._last_publish_results
            == results
        )

        assert page.retry_failed_button.isEnabled()

        retry_request = (
            page._publishing.build_failed_retry_request()
        )

        assert retry_request is not None
        assert retry_request.post == request.post
        assert retry_request.accounts == (account,)

    finally:
        page.shutdown()