"""PostsPage publishing tests."""

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
import pytest
from PySide6.QtWidgets import QCheckBox
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.posts_page import PostsPage
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from tests.modules.posts.views.posts_page_helpers import (
    FailingPublisher,
    InMemoryAccountRepository,
    PublishButtonStateRecordingPublisher,
    RecordingPublisher,
    create_list_recent_publications,
    create_posts_page,
    create_publication_id_generator,
    create_tag_services,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)


def test_posts_page_delegates_publish_request(qtbot) -> None:
    repository = InMemoryAccountRepository()
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    publisher = RecordingPublisher()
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
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert len(publisher.published_posts) == 1
    assert (
        publisher.published_posts[0].source.text
        == "Hello from SocialFlow"
    )


def test_posts_page_shows_status_after_publish(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.post_editor.text_editor.setPlainText(
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.publish_status.text() == "Main Facebook — Published"
    assert page.publish_status.property("status") == "success"

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.SUCCESS, 'Publishing completed'),
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)

    page.new_post_button.click()

    assert page.publish_status.text() == ""
    assert page.publish_status.property("status") == ""
    assert not page.publish_status._dismissal_timer.is_active


def test_posts_page_shows_error_when_publish_fails(qtbot) -> None:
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

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.post_editor.text_editor.setPlainText(
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.publish_status.text() == (
        "Main Facebook — Failed: Publishing failed. Please check the details."
    )
    assert page.publish_status.property("status") == "error"

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
        (NotificationSeverity.PROGRESS, 'Publishing started'),
        (NotificationSeverity.ERROR, 'Publishing failed'),
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_posts_page_shows_result_for_each_destination_when_one_fails(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook_account)
    repository.add(wordpress_account)

    facebook_publisher = FailingPublisher()
    wordpress_publisher = RecordingPublisher()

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
        "Hello from SocialFlow"
    )
    page.post_editor.title_editor.setText(
        "WordPress Test Title"
    )

    for checkbox in (
            page.post_editor.destination_selector._checkboxes
    ):
        checkbox.setChecked(True)

    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.publish_status.text() == (
        "Main Facebook — Failed: Publishing failed. Please check the details.\n"
        "Main Website — Published"
    )
    assert page.publish_status.property("status") == "error"
    assert len(wordpress_publisher.published_posts) == 1


def test_posts_page_updates_progress_for_each_account(qtbot) -> None:
    """Display per-account progress and final publishing results."""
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
        "Publishing progress test"
    )
    page.post_editor.title_editor.setText(
        "WordPress Test Title"
    )

    for checkbox in page.post_editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    progress_messages = []

    def record_progress(_result) -> None:
        progress_messages.append(page.publish_status.text())

    page._publishing._publishing_controller.progress.connect(record_progress)

    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

        assert page.publish_status.text() == (
            "Publishing 0 of 2 accounts..."
        )
        assert not page.post_editor.publish_button.isEnabled()

    assert progress_messages == [
        "Publishing 1 of 2 accounts...\n"
        "Main Facebook — Published",
        "Publishing 2 of 2 accounts...\n"
        "Main Website — Failed",
    ]

    assert page.publish_status.text() == (
        "Main Facebook — Published\n"
        "Main Website — Failed: Publishing failed. Please check the details."
    )
    assert page.publish_status.property("status") == "error"
    assert page.post_editor.publish_button.isEnabled()


def test_posts_page_reenables_publish_button_after_publish(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    publisher = RecordingPublisher()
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
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.post_editor.publish_button.isEnabled()


def test_posts_page_reenables_publish_button_after_failure(
    qtbot,
) -> None:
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
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.post_editor.publish_button.isEnabled()


def test_posts_page_disables_publish_button_during_publish(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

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
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    try:
        with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
        ):
            page.post_editor.publish_button.click()

            assert publisher.started.wait(timeout=2)
            assert page.publishing_is_running
            assert not page.post_editor.publish_button.isEnabled()

            publisher.release.set()
    finally:
        publisher.release.set()
        page.shutdown()

    assert not page.publishing_is_running
    assert page.post_editor.publish_button.isEnabled()


def test_posts_page_prevents_duplicate_publish_clicks(qtbot) -> None:
    """Repeated clicks must not start another publishing operation."""
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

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
        "Duplicate publishing protection test"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    try:
        with qtbot.waitSignal(page.publishing_finished, timeout=5000):
            page.post_editor.publish_button.click()

            assert publisher.started.wait(timeout=2)
            assert page.publishing_is_running
            assert not page.post_editor.publish_button.isEnabled()

            page.post_editor.publish_button.click()
            page.post_editor.publish_button.click()

            assert page.publishing_is_running

            publisher.release.set()
    finally:
        publisher.release.set()
        page.shutdown()

    assert not page.publishing_is_running
    assert page.post_editor.publish_button.isEnabled()
    assert publisher.publish_count == 1


def test_posts_page_clears_retry_state_after_unexpected_publishing_error(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter(
                {
                    PublishingDestination.FACEBOOK: FailingPublisher(),
                }
            ),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText("Hello from SocialFlow")
    page.post_editor.destination_selector._checkboxes[0].setChecked(True)

    with qtbot.waitSignal(page.publishing_finished, timeout=5000):
        page.post_editor.publish_button.click()

    assert page.retry_failed_button.isEnabled()
    assert page._publishing._last_publish_request is not None
    assert page._publishing._last_publish_results

    page._publishing._on_publish_error("Publishing could not be completed.")

    assert page._publishing._last_publish_request is None
    assert page._publishing._last_publish_results == ()
    assert not page.retry_failed_button.isEnabled()
    assert page.publish_status.text() == "Publish request failed."
    assert page.publish_status.property("status") == "error"

    page.shutdown()


def test_posts_page_recovers_after_unexpected_worker_failure(
    qtbot,
) -> None:
    from unittest.mock import patch

    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    publisher = RecordingPublisher()
    list_tags, create_tag = create_tag_services()

    publish_post = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
    )

    original_execute = publish_post.execute
    attempts = 0

    def execute(request, *, on_progress=None):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise RuntimeError("Unexpected internal publishing failure")

        return original_execute(
            request,
            on_progress=on_progress,
        )

    page = PostsPage(
        publish_post=publish_post,
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Hello from SocialFlow"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(True)

    try:
        with patch.object(publish_post, "execute", side_effect=execute):
            with qtbot.waitSignal(page.publishing_finished, timeout=5000):
                page.post_editor.publish_button.click()

            assert attempts == 1
            assert page.post_editor.publish_button.isEnabled()
            assert page._publishing._last_publish_request is None
            assert page._publishing._last_publish_results == ()
            assert not page.retry_failed_button.isEnabled()
            assert page.publish_status.property("status") == "error"

            with qtbot.waitSignal(page.publishing_finished, timeout=5000):
                page.post_editor.publish_button.click()

            assert attempts == 2
            assert len(publisher.published_posts) == 1
            assert page.post_editor.publish_button.isEnabled()
            assert not page._publishing._publishing_controller.is_running

            assert (
                publisher.published_posts[0].source.text
                == "Hello from SocialFlow"
            )

    finally:
        page.shutdown()


def test_publish_progress_ignored_after_shutdown(qtbot):
    """Late progress must not update the status after shutdown."""
    from typing import cast

    from socialflow.modules.posts.services.publish_result import PublishResult

    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page.shutdown()

        original_status = page.publish_status.text()
        original_completed = page._publishing._publishing_completed

        # The shutdown guard must return before accessing the result.
        result = cast(PublishResult, object())

        page._publishing._on_publish_progress(result)

        assert page._publishing._publishing_completed == original_completed
        assert page.publish_status.text() == original_status
    finally:
        page.shutdown()

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_publish_results_ignored_after_shutdown(qtbot):
    """Late results must not change publishing state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page.shutdown()

        original_results = page._publishing._last_publish_results
        original_status = page.publish_status.text()

        page._publishing._on_publish_results(())

        assert page._publishing._last_publish_results is original_results
        assert page.publish_status.text() == original_status
    finally:
        page.shutdown()

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_publish_error_ignored_after_shutdown(qtbot):
    """Late errors must not clear publishing state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page.shutdown()

        original_request = page._publishing._last_publish_request
        original_results = page._publishing._last_publish_results
        original_status = page.publish_status.text()

        page._publishing._on_publish_error("Delayed publishing error")

        assert page._publishing._last_publish_request is original_request
        assert page._publishing._last_publish_results is original_results
        assert page.publish_status.text() == original_status
    finally:
        page.shutdown()

    assert [
        (item.severity, item.title)
        for item in received
    ] == [
    ]
    assert all(item.source == "publishing" for item in received)
    assert all(item.technical_details is None for item in received)


def test_publishing_finished_ignored_after_shutdown(qtbot):
    """Late completion must not re-enable publishing controls."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page.shutdown()

        page.post_editor.publish_button.setEnabled(False)

        page._publishing._on_publishing_finished()

        assert page.post_editor.publish_button.isEnabled() is False
    finally:
        page.shutdown()


def test_publish_progress_accepted_before_shutdown(qtbot):
    """Publishing progress increments the counter while the page is active."""
    from socialflow.modules.posts.services.publish_result import PublishResult

    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]
        result = PublishResult(account=account, succeeded=True)

        original_completed = page._publishing._publishing_completed

        page._publishing._on_publish_progress(result)

        assert page._publishing._publishing_completed == original_completed + 1
    finally:
        page.shutdown()


def test_publish_results_accepted_before_shutdown(qtbot):
    """Publishing results are stored while the page is active."""
    from socialflow.modules.posts.services.publish_result import PublishResult

    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]
        result = PublishResult(account=account, succeeded=True)

        page._publishing._on_publish_results((result,))

        assert page._publishing._last_publish_results == (result,)
    finally:
        page.shutdown()


def test_publish_error_accepted_before_shutdown(qtbot):
    """Publishing errors update the status while the page is active."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._publishing._on_publish_error("Simulated publishing failure")

        assert page.publish_status.text() == "Publish request failed."
    finally:
        page.shutdown()


def test_publishing_finished_accepted_before_shutdown(qtbot):
    """Publishing completion restores the publish button."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        editor = page.post_editor
        editor.destination_selector._checkboxes[0].setChecked(True)
        editor.text_editor.setPlainText("Publishing completion test")

        assert editor.publish_button.isEnabled()

        editor.set_publishing_busy(True)

        assert not editor.publish_button.isEnabled()

        page._publishing._on_publishing_finished()

        assert editor.publish_button.isEnabled() is True
    finally:
        page.shutdown()


def test_publish_progress_accepted_when_worker_is_idle(qtbot, monkeypatch):
    """Queued progress remains valid after the worker stops."""
    from socialflow.modules.posts.services.publish_result import PublishResult

    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]
        result = PublishResult(account=account, succeeded=True)

        with monkeypatch.context() as patch:
            patch.setattr(
                type(page._publishing._publishing_controller),
                "is_running",
                property(lambda self: False),
            )

            original_completed = page._publishing._publishing_completed

            page._publishing._on_publish_progress(result)

            assert page._publishing._publishing_completed == original_completed + 1
            assert account.name in page.publish_status.text()
    finally:
        page.shutdown()


def test_publish_error_accepted_when_worker_is_idle(qtbot, monkeypatch):
    """Queued errors remain valid after the worker stops."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(
                type(page._publishing._publishing_controller),
                "is_running",
                property(lambda self: False),
            )

            page._publishing._on_publish_error("Queued publishing error")

            assert page.publish_status.text() == "Publish request failed."
            assert page._publishing._last_publish_request is None
            assert page._publishing._last_publish_results == ()
    finally:
        page.shutdown()


def test_posts_page_recovers_across_success_failure_success_sequence(
    qtbot,
) -> None:
    """Consecutive operations reset UI state after an unexpected failure."""
    from unittest.mock import patch

    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    publisher = RecordingPublisher()
    list_tags, create_tag = create_tag_services()

    publish_post = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
    )

    original_execute = publish_post.execute
    attempts = 0

    def execute(request, *, on_progress=None):
        nonlocal attempts
        attempts += 1

        if attempts == 2:
            raise RuntimeError("Unexpected second-operation failure")

        return original_execute(
            request,
            on_progress=on_progress,
        )

    page = PostsPage(
        publish_post=publish_post,
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "Consecutive publishing recovery"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(True)

    try:
        with patch.object(publish_post, "execute", side_effect=execute):
            # First operation succeeds.
            with qtbot.waitSignal(page.publishing_finished, timeout=5000):
                page.post_editor.publish_button.click()

            assert attempts == 1
            assert len(publisher.published_posts) == 1
            assert page.post_editor.publish_button.isEnabled()
            assert not page.retry_failed_button.isEnabled()
            assert len(page._publishing._last_publish_results) == 1
            assert page._publishing._last_publish_results[0].succeeded

            # Second operation encounters an unexpected worker error.
            with qtbot.waitSignal(page.publishing_finished, timeout=5000):
                page.post_editor.publish_button.click()

            assert attempts == 2
            assert len(publisher.published_posts) == 1
            assert page._publishing._last_publish_request is None
            assert page._publishing._last_publish_results == ()
            assert not page.retry_failed_button.isEnabled()
            assert page.post_editor.publish_button.isEnabled()
            assert page.publish_status.property("status") == "error"

            # Third operation succeeds without recreating PostsPage.
            with qtbot.waitSignal(page.publishing_finished, timeout=5000):
                page.post_editor.publish_button.click()

            assert attempts == 3
            assert len(publisher.published_posts) == 2
            assert page.post_editor.publish_button.isEnabled()
            assert not page.retry_failed_button.isEnabled()
            assert len(page._publishing._last_publish_results) == 1
            assert page._publishing._last_publish_results[0].succeeded
            assert not page.publishing_is_running
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    "outcome, expected_severity, expected_title",
    [
        (
            "history",
            NotificationSeverity.WARNING,
            "Publishing completed with warnings",
        ),
        (
            "cleanup",
            NotificationSeverity.WARNING,
            "Publishing completed with warnings",
        ),
        (
            "empty",
            NotificationSeverity.ERROR,
            "Publishing outcome unavailable",
        ),
    ],
)
def test_publishing_notification_warning_outcomes(
    qtbot,
    outcome,
    expected_severity,
    expected_title,
):
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    account = page.post_editor.destination_selector._accounts[0]
    sensitive_error = RuntimeError("Sensitive error: secret-token")

    if outcome == "empty":
        results = ()
    else:
        results = (
            PublishResult(
                account=account,
                succeeded=True,
                persistence_error=(
                    sensitive_error if outcome == "history" else None
                ),
                cleanup_error=(
                    sensitive_error if outcome == "cleanup" else None
                ),
            ),
        )

    try:
        page._publishing._on_publish_results(results)

        assert len(received) == 1
        notification = received[0]

        assert notification.severity == expected_severity
        assert notification.title == expected_title
        assert notification.source == "publishing"
        assert notification.technical_details is None
        assert "secret-token" not in notification.message
        assert account.name not in notification.message
        assert not page.retry_failed_button.isEnabled()

        if outcome == "history":
            assert "Local publication history" in notification.message
        elif outcome == "cleanup":
            assert "Resource cleanup is incomplete" in notification.message
    finally:
        page.shutdown()


def test_publishing_worker_error_notification_is_safe(qtbot):
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._publishing._on_publish_error("Sensitive worker error: secret-token")

        assert len(received) == 1
        notification = received[0]

        assert notification.severity == NotificationSeverity.ERROR
        assert notification.title == "Publishing interrupted"
        assert notification.source == "publishing"
        assert notification.technical_details is None
        assert "secret-token" not in notification.message
        assert "secret-token" not in page.publish_status.text()
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    "stage",
    ["preparation", "creation"],
)
def test_wordpress_preparation_failure_notification_is_safe(
    qtbot,
    stage,
):
    page = create_posts_page()
    qtbot.addWidget(page)

    account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    page._wordpress_tag_preparation._pending_publish_request = PublishRequest(
        post=Post(
            text="Publishing preparation test",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )

    page._wordpress_tag_preparation._preparing_wordpress_account = account

    editor = page.post_editor
    editor.set_accounts((account,))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.title_editor.setText("Preparation test title")
    editor.text_editor.setPlainText("Publishing preparation test")

    assert editor.publish_button.isEnabled()

    editor.set_publishing_busy(True)

    assert not editor.publish_button.isEnabled()

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        if stage == "preparation":
            page._wordpress_tag_preparation._on_wordpress_tag_preparation_error(
                "Sensitive preparation error: secret-token"
            )
        else:
            page._wordpress_tag_preparation._on_wordpress_tag_creation_error(
                "Sensitive creation error: secret-token"
            )

        assert len(received) == 1
        notification = received[0]

        assert notification.severity == NotificationSeverity.ERROR
        assert notification.title == "Publishing preparation failed"
        assert notification.source == "publishing"
        assert notification.technical_details is None
        assert "secret-token" not in notification.message
        assert "secret-token" not in page.publish_status.text()
        assert page.publish_status.text() in (
            "WordPress tags could not be prepared.",
            "WordPress tags could not be created.",
        )
        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page.post_editor.publish_button.isEnabled()
    finally:
        page.shutdown()


def test_publishing_finished_preserves_invalid_draft(qtbot) -> None:
    """Publishing completion must not enable an invalid draft."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        editor = page.post_editor
        editor.set_publishing_busy(True)

        page._publishing._on_publishing_finished()

        assert not editor.publish_button.isEnabled()
    finally:
        page.shutdown()


def test_wordpress_cancellation_preserves_invalid_draft(qtbot) -> None:
    """Preparation cancellation must not enable an invalid draft."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        editor = page.post_editor
        editor.set_publishing_busy(True)

        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        assert not editor.publish_button.isEnabled()
    finally:
        page.shutdown()


def test_publishing_finished_revalidates_modified_draft(qtbot) -> None:
    """Publishing completion must validate the current draft."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        editor = page.post_editor
        checkboxes = editor.destination_selector.findChildren(QCheckBox)

        assert len(checkboxes) == 1

        checkboxes[0].setChecked(True)
        editor.text_editor.setPlainText("Initial publishing content")

        assert editor.publish_button.isEnabled()

        editor.set_publishing_busy(True)
        editor.text_editor.clear()

        assert not editor.publish_button.isEnabled()

        page._publishing._on_publishing_finished()

        assert not editor.publish_button.isEnabled()

        editor.text_editor.setPlainText("New publishing content")

        assert editor.publish_button.isEnabled()
    finally:
        page.shutdown()


def test_publish_progress_displays_uncertain_outcome(qtbot):
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]

        result = PublishResult(
            account=account,
            succeeded=False,
            error=PublicationOutcomeUnknownError(
                "Sensitive diagnostic: secret-token"
            ),
        )

        page._publishing._publishing_completed = 0
        page._publishing._publishing_total = 1

        page._publishing._on_publish_progress(result)

        assert page._publishing._publishing_completed == 1
        assert (
            f"{account.name} — Unconfirmed"
            in page.publish_status.text()
        )
        assert "Failed" not in page.publish_status.text()
        assert "secret-token" not in page.publish_status.text()
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    ("succeeded", "failed", "unconfirmed"),
    [
        (0, 0, 1),
        (1, 0, 1),
        (0, 1, 1),
        (1, 1, 1),
        (0, 0, 2),
    ],
)
def test_publishing_notification_reports_uncertain_outcomes(
    qtbot,
    succeeded: int,
    failed: int,
    unconfirmed: int,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    total = succeeded + failed + unconfirmed

    accounts = tuple(
        Account(
            name=f"Private account {index}",
            destination=PublishingDestination.FACEBOOK,
        )
        for index in range(total)
    )

    results = tuple(
        PublishResult(
            account=account,
            succeeded=index < succeeded,
            error=(
                None
                if index < succeeded
                else RuntimeError("Sensitive failure: secret-token")
                if index < succeeded + failed
                else PublicationOutcomeUnknownError(
                    "Sensitive uncertainty: secret-token"
                )
            ),
        )
        for index, account in enumerate(accounts)
    )

    try:
        page._publishing._on_publish_results(results)

        assert len(received) == 1

        notification = received[0]

        assert notification.severity == NotificationSeverity.WARNING
        assert notification.title == "Publishing outcome unconfirmed"
        assert notification.source == "publishing"
        assert notification.technical_details is None

        assert (
            f"Published successfully to {succeeded} of "
            f"{total} accounts."
            in notification.message
        )

        assert (
            f"Unconfirmed accounts: {unconfirmed}."
            in notification.message
        )

        if failed:
            assert (
                f"Failed accounts: {failed}."
                in notification.message
            )
        else:
            assert "Failed accounts:" not in notification.message

        assert (
            "Check the destination accounts before publishing again "
            "to avoid duplicate posts."
            in notification.message
        )

        assert "secret-token" not in notification.message
        assert all(
            account.name not in notification.message
            for account in accounts
        )
    finally:
        page.shutdown()


@pytest.mark.parametrize(
    ("destination", "error", "guidance"),
    [
        (
            PublishingDestination.FACEBOOK,
            FacebookApiError(message="secret-token", code=190),
            "Facebook access token expired or invalid. "
            "Reconnect the Facebook Page.",
        ),
        (
            PublishingDestination.FACEBOOK,
            FacebookPageAccessError("secret-token"),
            "Facebook Page credentials could not be verified. "
            "Reconnect the Facebook Page in Accounts.",
        ),
        (
            PublishingDestination.FACEBOOK,
            FacebookApiError(message="secret-token", code=10),
            "Facebook Page permissions are insufficient. "
            "Check the Page access permissions.",
        ),
        (
            PublishingDestination.FACEBOOK,
            FacebookApiError(message="secret-token", code=200),
            "Facebook Page permissions are insufficient. "
            "Check the Page access permissions.",
        ),
        (
            PublishingDestination.FACEBOOK,
            FacebookApiError(message="secret-token", code=100),
            None,
        ),
        (
            PublishingDestination.FACEBOOK,
            FacebookApiError(
                message="secret-token",
                is_transient=True,
            ),
            None,
        ),
        (
            PublishingDestination.FACEBOOK,
            RuntimeError("secret-token"),
            None,
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramApiError(message="secret-token", code=190),
            "Instagram access token expired or invalid. "
            "Reconnect the Instagram account.",
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramAccountAccessError("secret-token"),
            "Instagram account credentials could not be verified. "
            "Reconnect the Instagram account in Accounts.",
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramApiError(message="secret-token", code=10),
            "Instagram account permissions are insufficient. "
            "Check the Instagram publishing permissions.",
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramApiError(message="secret-token", code=200),
            "Instagram account permissions are insufficient. "
            "Check the Instagram publishing permissions.",
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramApiError(message="secret-token", code=100),
            None,
        ),
        (
            PublishingDestination.INSTAGRAM,
            InstagramApiError(
                message="secret-token",
                is_transient=True,
            ),
            None,
        ),
        (
            PublishingDestination.INSTAGRAM,
            FacebookApiError(message="secret-token", code=190),
            "Facebook access token expired or invalid. "
            "Reconnect the Facebook Page.",
        ),
        (
            PublishingDestination.INSTAGRAM,
            RuntimeError("secret-token"),
            None,
        ),
    ],
)
@pytest.mark.parametrize("mixed_outcomes", [False, True])
def test_publishing_notification_includes_safe_credential_guidance(
    qtbot,
    destination: PublishingDestination,
    error: Exception,
    guidance: str | None,
    mixed_outcomes: bool,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    def make_account(index: int) -> Account:
        return Account(
            name=f"Private account {index}",
            destination=destination,
        )

    results = [
        PublishResult(
            account=make_account(index),
            succeeded=False,
            error=error,
        )
        for index in range(2)
    ]

    expected_message = (
        "Published successfully to 0 of 2 accounts. Failed accounts: 2."
    )

    if mixed_outcomes:
        results.extend(
            [
                PublishResult(
                    account=make_account(2),
                    succeeded=True,
                ),
                PublishResult(
                    account=make_account(3),
                    succeeded=False,
                    error=PublicationOutcomeUnknownError("secret-token"),
                ),
            ]
        )

        expected_message = (
            "Published successfully to 1 of 4 accounts. Failed accounts: 2."
            " Unconfirmed accounts: 1."
            " Check the destination accounts before publishing again "
            "to avoid duplicate posts."
        )

    if guidance is not None:
        expected_message += f" {guidance}"

    try:
        page._publishing._on_publish_results(tuple(results))

        assert len(received) == 1
        notification = received[0]

        assert notification.source == "publishing"
        assert notification.technical_details is None
        assert notification.message == expected_message

        if mixed_outcomes:
            assert notification.severity is NotificationSeverity.WARNING
            assert notification.title == "Publishing outcome unconfirmed"
        else:
            assert notification.severity is NotificationSeverity.ERROR
            assert notification.title == "Publishing failed"

        assert "secret-token" not in notification.message

        assert all(
            result.account.name not in notification.message
            for result in results
        )

        if guidance is not None:
            assert guidance in page.publish_status.text()

    finally:
        page.shutdown()