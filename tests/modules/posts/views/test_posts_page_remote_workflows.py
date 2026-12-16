"""PostsPage remote workflows tests."""

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from datetime import datetime
from PySide6.QtWidgets import QCheckBox
from socialflow.modules.posts.models.remote_media import RemoteMedia
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_tags import ListTags
from socialflow.modules.posts.services.null_tag_provider import NullTagProvider
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.posts_page import PostsPage
from threading import Event
from unittest.mock import Mock
from socialflow.modules.posts.models.remote_post import RemotePost
from socialflow.modules.posts.components.remote_media_selection_dialog import (
    RemoteMediaSelectionDialog,
)
from tests.modules.posts.views.posts_page_helpers import (
    AccountTagProvider,
    InMemoryAccountRepository,
    create_list_recent_publications,
    create_posts_page,
    create_publication_id_generator,
)


def test_posts_page_loads_remote_wordpress_posts(qtbot):
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository = InMemoryAccountRepository()
    repository.add(account)

    remote_post = RemotePost(
        remote_id="123",
        destination=PublishingDestination.WORDPRESS,
        content="Remote WordPress test post",
        title="Remote WordPress test title",
        published_at=datetime(2026, 10, 15, 12, 0),
        status="publish",
    )

    list_remote_posts = Mock()
    list_remote_posts.execute.return_value = (remote_post,)

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(AccountTagProvider({account: ()})),
        create_tag=CreateTag(AccountTagProvider({account: ()})),
        list_recent_publications=create_list_recent_publications(),
        list_remote_posts=list_remote_posts,
    )
    qtbot.addWidget(page)

    try:
        with qtbot.waitSignal(
            page._remote_posts._remote_post_loading_controller.posts_ready,
            timeout=5000,
        ):
            page.post_editor.destination_selector._checkboxes[0].setChecked(
                True
            )

        qtbot.waitUntil(
            lambda: page.remote_posts_panel.posts_list.count() == 1,
            timeout=5000,
        )

        assert (
                "Remote WordPress test title"
                in page.remote_posts_panel.posts_list.item(0).text()
        )

        list_remote_posts.execute.assert_called_once_with(
            account=account,
            limit=5,
        )
    finally:
        page.shutdown()


def test_posts_page_ignores_outdated_remote_posts(qtbot):
    first_account = Account(
        name="First WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second_account = Account(
        name="Second WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository = InMemoryAccountRepository()
    repository.add(first_account)
    repository.add(second_account)

    first_started = Event()
    release_first = Event()

    def retrieve_posts(**kwargs):
        selected_account = kwargs["account"]

        if selected_account == first_account:
            first_started.set()

            if not release_first.wait(timeout=5):
                raise TimeoutError("First request was not released")

            return (
                RemotePost(
                    remote_id="101",
                    destination=PublishingDestination.WORDPRESS,
                    content="Outdated first account post",
                    title="Outdated first account title",
                    published_at=datetime(2026, 10, 15, 12, 0),
                    status="publish",
                ),
            )

        return (
            RemotePost(
                remote_id="202",
                destination=PublishingDestination.WORDPRESS,
                content="Current second account post",
                title="Current second account title",
                published_at=datetime(2026, 10, 15, 13, 0),
                status="publish",
            ),
        )

    list_remote_posts = Mock()
    list_remote_posts.execute.side_effect = retrieve_posts

    tag_provider = AccountTagProvider({
        first_account: (),
        second_account: (),
    })

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(tag_provider),
        create_tag=CreateTag(tag_provider),
        list_recent_publications=create_list_recent_publications(),
        list_remote_posts=list_remote_posts,
    )
    qtbot.addWidget(page)

    try:
        page.post_editor.destination_selector._checkboxes[0].setChecked(
            True
        )

        qtbot.waitUntil(first_started.is_set, timeout=5000)

        selector = page.post_editor.destination_selector

        first_index = selector._accounts.index(first_account)
        second_index = selector._accounts.index(second_account)

        selector._checkboxes[first_index].setChecked(False)
        selector._checkboxes[second_index].setChecked(True)

        assert page.post_editor.selected_accounts() == (second_account,)

        release_first.set()

        qtbot.waitUntil(
            lambda: (
                page.remote_posts_panel.posts_list.count() == 1
                and "Current second account title"
                in page.remote_posts_panel.posts_list.item(0).text()
            ),
            timeout=5000,
        )

        assert "Outdated first account title" not in (
            page.remote_posts_panel.posts_list.item(0).text()
        )
    finally:
        release_first.set()
        page.shutdown()


def test_posts_page_shows_remote_post_retrieval_error(qtbot):
    account = Account(
        name="WordPress Error Test",
        destination=PublishingDestination.WORDPRESS,
    )

    repository = InMemoryAccountRepository()
    repository.add(account)

    list_remote_posts = Mock()
    list_remote_posts.execute.side_effect = RuntimeError(
        "WordPress server unavailable"
    )

    tag_provider = AccountTagProvider({
        account: (),
    })

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(tag_provider),
        create_tag=CreateTag(tag_provider),
        list_recent_publications=create_list_recent_publications(),
        list_remote_posts=list_remote_posts,
    )
    qtbot.addWidget(page)

    try:
        page.post_editor.destination_selector._checkboxes[0].setChecked(
            True
        )

        qtbot.waitUntil(
            lambda: (
                "WordPress posts could not be retrieved."
                in page.remote_posts_panel.status_label.text()
            ),
            timeout=5000,
        )

        assert page.remote_posts_panel.posts_list.count() == 0

        list_remote_posts.execute.assert_called_once_with(
            account=account,
            limit=5,
        )
    finally:
        page.shutdown()


def _create_featured_media_test_page(qtbot):
    """Build a PostsPage with one loaded WordPress post."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository = InMemoryAccountRepository()
    repository.add(account)

    remote_post = RemotePost(
        remote_id="123",
        destination=PublishingDestination.WORDPRESS,
        content="Original content",
        published_at=datetime(2026, 10, 15, 12, 0),
        status="publish",
        featured_media_id=456,
    )

    update_remote_post = Mock()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(NullTagProvider()),
        create_tag=CreateTag(NullTagProvider()),
        list_recent_publications=create_list_recent_publications(),
        update_remote_post=update_remote_post,
    )
    qtbot.addWidget(page)

    # Select the WordPress destination using Qt's public widget API.
    selector = page.post_editor.destination_selector
    checkboxes = selector.findChildren(QCheckBox)

    assert len(checkboxes) == 1
    checkboxes[0].setChecked(True)

    # Simulate the state after remote posts have finished loading.
    page._remote_posts._loaded_remote_posts_account = account
    page._remote_posts._loaded_remote_posts = (remote_post,)

    page.remote_posts_panel.show_posts((remote_post,))
    page.remote_posts_panel.posts_list.setCurrentRow(0)

    return page, account, update_remote_post


# noinspection PyProtectedMember
def _open_test_media_dialog(page, account):
    """Simulate an open picker for the currently selected post."""
    dialog = RemoteMediaSelectionDialog(page)

    page._remote_media._remote_media_dialog = dialog
    page._remote_media._remote_media_loading_account = account
    page._remote_media._remote_media_loading_generation = (
        page._remote_posts._remote_posts_generation
    )
    page._remote_media._remote_media_loading_shutting_down = False

    selected_row = page.remote_posts_panel.posts_list.currentRow()
    page._remote_media._remote_media_selected_post_id = (
        page._remote_posts._loaded_remote_posts[selected_row].remote_id
    )

    dialog.finished.connect(page._remote_media._on_remote_media_dialog_finished)

    return dialog


def test_posts_page_assigns_featured_media(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        panel = page.remote_posts_panel

        panel.featured_media_checkbox.setChecked(True)
        panel.featured_media_input.setValue(789)

        assert panel.save_button.isEnabled()

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.post_updated,
            timeout=5000,
        ):
            panel.save_button.click()

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            featured_media_id=789,
        )
    finally:
        page.shutdown()


def test_posts_page_removes_featured_media(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        panel = page.remote_posts_panel

        panel.featured_media_checkbox.setChecked(True)
        panel.featured_media_input.setValue(0)

        assert panel.save_button.isEnabled()

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.post_updated,
            timeout=5000,
        ):
            panel.save_button.click()

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            featured_media_id=0,
        )
    finally:
        page.shutdown()


def test_posts_page_preserves_featured_media_after_update_error(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    update_remote_post.execute.side_effect = RuntimeError(
        "WordPress update failed"
    )

    try:
        panel = page.remote_posts_panel

        panel.featured_media_checkbox.setChecked(True)
        panel.featured_media_input.setValue(789)

        assert panel.save_button.isEnabled()

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.error_occurred,
            timeout=5000,
        ):
            panel.save_button.click()

        assert panel.featured_media_checkbox.isChecked()
        assert panel.featured_media_input.value() == 789

        assert panel.content_editor.isEnabled()
        assert panel.featured_media_checkbox.isEnabled()
        assert panel.featured_media_input.isEnabled()
        assert panel.save_button.isEnabled()

        assert (
            "The WordPress post could not be updated."
            in panel.status_label.text()
        )

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            featured_media_id=789,
        )
    finally:
        page.shutdown()


def test_posts_page_rejects_invalid_featured_media_id(qtbot):
    page, _, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        page._remote_editing.save_with_media(
            remote_id="123",
            content="Original content",
            tags=None,
            featured_media_id=-1,
        )

        update_remote_post.execute.assert_not_called()

        assert (
            "non-negative integer"
            in page.remote_posts_panel.status_label.text()
        )

        assert page.remote_posts_panel.content_editor.isEnabled()
    finally:
        page.shutdown()


def test_media_dialog_does_not_apply_cancelled_selection(qtbot):
    page = create_posts_page()
    qtbot.addWidget(page)

    dialog = RemoteMediaSelectionDialog(page)
    page._remote_media._remote_media_dialog = dialog

    dialog.finished.connect(page._remote_media._on_remote_media_dialog_finished)

    dialog.reject()

    assert page._remote_media._remote_media_dialog is None
    assert not page.remote_posts_panel.featured_media_checkbox.isChecked()


def test_media_selection_applies_selected_image(qtbot):
    page, account, _ = _create_featured_media_test_page(qtbot)

    try:
        dialog = _open_test_media_dialog(page, account)

        media = RemoteMedia(
            remote_id=789,
            destination=PublishingDestination.WORDPRESS,
            source_url="https://example.com/image.jpg",
            title="Featured image",
        )

        page._remote_media._on_remote_media_loaded((media,))

        assert dialog.media_list.count() == 1

        dialog.media_list.setCurrentRow(0)
        dialog.accept()

        assert page._remote_media._remote_media_dialog is None
        assert page.remote_posts_panel.featured_media_checkbox.isChecked()
        assert page.remote_posts_panel.featured_media_input.value() == 789
    finally:
        page.shutdown()


def test_media_selection_does_not_apply_to_different_post(qtbot):
    page, account, _ = _create_featured_media_test_page(qtbot)

    try:
        dialog = _open_test_media_dialog(page, account)

        media = RemoteMedia(
            remote_id=789,
            destination=PublishingDestination.WORDPRESS,
            source_url="https://example.com/image.jpg",
            title="Featured image",
        )

        page._remote_media._on_remote_media_loaded((media,))
        dialog.media_list.setCurrentRow(0)

        second_post = RemotePost(
            remote_id="124",
            destination=PublishingDestination.WORDPRESS,
            content="Second post",
            published_at=datetime(2026, 10, 16, 12, 0),
            status="publish",
            featured_media_id=555,
        )

        page._remote_posts._loaded_remote_posts = (
            page._remote_posts._loaded_remote_posts[0],
            second_post,
        )

        page.remote_posts_panel.show_posts(page._remote_posts._loaded_remote_posts)
        page.remote_posts_panel.posts_list.setCurrentRow(1)

        dialog.accept()

        assert page._remote_media._remote_media_dialog is None
        assert page.remote_posts_panel.featured_media_input.value() == 555
        assert not page.remote_posts_panel.featured_media_checkbox.isChecked()
    finally:
        page.shutdown()


def test_media_loading_error_preserves_featured_image(qtbot):
    page, account, _ = _create_featured_media_test_page(qtbot)

    try:
        dialog = _open_test_media_dialog(page, account)

        page._remote_media._on_remote_media_error("HTTP 403")

        assert (
            "WordPress media could not be retrieved."
            in dialog.status_label.text()
        )
        assert dialog.media_list.count() == 0
        assert not dialog.select_button.isEnabled()

        dialog.reject()

        assert page._remote_media._remote_media_dialog is None
        assert page.remote_posts_panel.featured_media_input.value() == 456
        assert not page.remote_posts_panel.featured_media_checkbox.isChecked()
    finally:
        page.shutdown()


def test_posts_page_saves_wordpress_status_only(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        panel = page.remote_posts_panel

        panel.post_status_selector.setCurrentIndex(
            panel.post_status_selector.findData("draft")
        )

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.post_updated,
            timeout=5000,
        ):
            panel.save_button.click()

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            status="draft",
        )
    finally:
        page.shutdown()


def test_posts_page_saves_status_with_featured_media(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        panel = page.remote_posts_panel

        panel.featured_media_checkbox.setChecked(True)
        panel.featured_media_input.setValue(789)
        panel.post_status_selector.setCurrentIndex(
            panel.post_status_selector.findData("draft")
        )

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.post_updated,
            timeout=5000,
        ):
            panel.save_button.click()

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            featured_media_id=789,
            status="draft",
        )
    finally:
        page.shutdown()


def test_posts_page_preserves_status_after_update_error(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    update_remote_post.execute.side_effect = RuntimeError(
        "WordPress update failed"
    )

    try:
        panel = page.remote_posts_panel

        panel.post_status_selector.setCurrentIndex(
            panel.post_status_selector.findData("draft")
        )

        with qtbot.waitSignal(
            page._remote_editing._remote_post_updating_controller.error_occurred,
            timeout=5000,
        ):
            panel.save_button.click()

        assert panel.post_status_selector.isEnabled()
        assert panel.post_status_selector.currentData() == "draft"
        assert panel.save_button.isEnabled()
        assert "The WordPress post could not be updated." in panel.status_label.text()

        update_remote_post.execute.assert_called_once_with(
            account=account,
            post_id=123,
            content="Original content",
            status="draft",
        )
    finally:
        page.shutdown()


def test_shutdown_ignores_late_remote_post_update_success(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_update_succeeded = False

        page.shutdown()

        page._remote_editing._on_remote_post_updated()
        page._remote_editing._on_remote_post_update_finished()

        assert not page._remote_editing._remote_post_update_succeeded
        assert page._remote_editing._remote_post_updating_shutting_down
    finally:
        page.shutdown()


def test_shutdown_ignores_late_remote_post_update_error(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_editing._remote_post_updating_account = account

        original_status = page.remote_posts_panel.status_label.text()

        page.shutdown()

        page._remote_editing._on_remote_post_update_error(
            "Late WordPress update failure"
        )

        assert (
            page.remote_posts_panel.status_label.text()
            == original_status
        )
        assert page._remote_editing._remote_post_updating_shutting_down
    finally:
        page.shutdown()

    assert received == []


def test_remote_post_update_error_ignores_previous_account(qtbot):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    try:
        page._remote_editing._remote_post_updating_account = account

        # Simulate switching away from the account that started the save.
        page._remote_posts._loaded_remote_posts_account = None
        page._remote_posts._loaded_remote_posts = ()
        page.remote_posts_panel.show_empty()

        original_status = page.remote_posts_panel.status_label.text()

        page._remote_editing._on_remote_post_update_error(
            "Old account WordPress failure"
        )

        assert page.remote_posts_panel.status_label.text() == original_status
        assert page.remote_posts_panel.posts_list.count() == 0
        assert not page.remote_posts_panel.content_editor.isEnabled()
        assert not page.remote_posts_panel.save_button.isEnabled()
    finally:
        page.shutdown()


def test_remote_post_update_success_does_not_refresh_previous_account(
    qtbot,
    monkeypatch,
):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    refresh_calls = []
    monkeypatch.setattr(
        page._remote_posts,
        "refresh",
        lambda: refresh_calls.append(True),
    )

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_update_succeeded = True

        # The active account has changed before the update completes.
        page._remote_posts._loaded_remote_posts_account = None
        page._remote_posts._loaded_remote_posts = ()
        page.remote_posts_panel.show_empty()

        page._remote_editing._on_remote_post_update_finished()

        assert refresh_calls == []
        assert page._remote_editing._remote_post_updating_account is None
        assert not page._remote_editing._remote_post_update_succeeded
        assert page.remote_posts_panel.posts_list.count() == 0
    finally:
        page.shutdown()


def test_remote_post_update_failure_does_not_restore_new_account_editor(
    qtbot,
    monkeypatch,
):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    restore_calls = []
    monkeypatch.setattr(
        page.remote_posts_panel,
        "restore_editing",
        lambda: restore_calls.append(True),
    )

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_update_succeeded = False

        # The previous save finishes after its account was deselected.
        page._remote_posts._loaded_remote_posts_account = None
        page._remote_posts._loaded_remote_posts = ()
        page.remote_posts_panel.show_empty()

        page._remote_editing._on_remote_post_update_finished()

        assert restore_calls == []
        assert page._remote_editing._remote_post_updating_account is None
        assert not page._remote_editing._remote_post_update_succeeded
    finally:
        page.shutdown()


def test_remote_post_update_success_ignores_reselected_same_account(
    qtbot,
    monkeypatch,
):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    refresh_calls = []
    monkeypatch.setattr(
        page._remote_posts,
        "refresh",
        lambda: refresh_calls.append(True),
    )

    try:
        # An update started in the original account session.
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )
        page._remote_editing._remote_post_update_succeeded = True

        # Switching away invalidates the original session.
        page._remote_posts._remote_posts_generation += 1
        page._remote_posts._loaded_remote_posts_account = None
        page._remote_posts._loaded_remote_posts = ()
        page.remote_posts_panel.show_empty()

        # The user returns to the same account.
        page._remote_posts._remote_posts_generation += 1
        page._remote_posts._loaded_remote_posts_account = account

        page._remote_editing._on_remote_post_update_finished()

        assert refresh_calls == []
        assert page._remote_editing._remote_post_updating_account is None
        assert not page._remote_editing._remote_post_update_succeeded
    finally:
        page.shutdown()


def test_remote_post_update_error_ignores_reselected_same_account(
    qtbot,
    monkeypatch,
):
    page, account, update_remote_post = (
        _create_featured_media_test_page(qtbot)
    )

    restore_calls = []
    monkeypatch.setattr(
        page.remote_posts_panel,
        "restore_editing",
        lambda: restore_calls.append(True),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )

        # Leave the original session.
        page._remote_posts._remote_posts_generation += 1
        page._remote_posts._loaded_remote_posts_account = None
        page._remote_posts._loaded_remote_posts = ()
        page.remote_posts_panel.show_empty()

        # Return to the same account in a different session.
        page._remote_posts._remote_posts_generation += 1
        page._remote_posts._loaded_remote_posts_account = account

        original_status = (
            page.remote_posts_panel.status_label.text()
        )

        page._remote_editing._on_remote_post_update_error(
            "Failure from the previous account session"
        )

        assert restore_calls == []
        assert (
            page.remote_posts_panel.status_label.text()
            == original_status
        )
    finally:
        page.shutdown()

    assert received == []


def test_remote_post_update_success_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    page, account, _ = _create_featured_media_test_page(qtbot)
    refresh_calls = []

    monkeypatch.setattr(
        page._remote_posts,
        "refresh",
        lambda: refresh_calls.append(True),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )
        page._remote_editing._remote_post_update_succeeded = True

        page._remote_editing._on_remote_post_update_finished()

        assert refresh_calls == [True]
        assert page.remote_posts_panel.status_label.text() == (
            "WordPress post updated successfully."
        )
        assert page._remote_editing._remote_post_updating_account is None
        assert page._remote_editing._remote_post_updating_generation is None
        assert not page._remote_editing._remote_post_update_succeeded
    finally:
        page.shutdown()

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.SUCCESS
    assert notification.title == 'Post updated'
    assert notification.source == "posts"
    assert notification.technical_details is None
    assert notification.message


def test_remote_post_update_error_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    page, account, _ = _create_featured_media_test_page(qtbot)
    restore_calls = []

    monkeypatch.setattr(
        page.remote_posts_panel,
        "restore_editing",
        lambda: restore_calls.append(True),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )

        page._remote_editing._on_remote_post_update_error(
            "WordPress permission denied"
        )

        assert page.remote_posts_panel.status_label.text() == (
            "The WordPress post could not be updated."
        )
        assert restore_calls == [True]
    finally:
        page.shutdown()

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Post update failed'
    assert notification.source == "posts"
    assert notification.technical_details is None
    assert notification.message


def test_remote_post_update_failure_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    page, account, _ = _create_featured_media_test_page(qtbot)
    restore_calls = []

    monkeypatch.setattr(
        page.remote_posts_panel,
        "restore_editing",
        lambda: restore_calls.append(True),
    )

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )
        page._remote_editing._remote_post_update_succeeded = False

        page._remote_editing._on_remote_post_update_finished()

        assert restore_calls == [True]
        assert page._remote_editing._remote_post_updating_account is None
        assert page._remote_editing._remote_post_updating_generation is None
        assert not page._remote_editing._remote_post_update_succeeded
    finally:
        page.shutdown()


def test_remote_posts_loading_ignores_reselected_same_account(
    qtbot,
    monkeypatch,
):
    """An old A request must not populate a newly selected A session."""
    page, account, _ = _create_featured_media_test_page(qtbot)

    stale_posts = (
        RemotePost(
            remote_id="999",
            destination=PublishingDestination.WORDPRESS,
            content="Outdated response",
            published_at=datetime(2026, 10, 15, 12, 0),
            status="publish",
        ),
    )

    displayed_posts = []
    monkeypatch.setattr(
        page.remote_posts_panel,
        "show_posts",
        lambda posts: displayed_posts.append(posts),
    )

    try:
        # The original request started for account A.
        page._remote_posts._remote_post_loading_account = account
        original_generation = page._remote_posts._remote_posts_generation

        # Simulate leaving A and returning to A.
        page._remote_posts._remote_posts_generation += 2
        page._remote_posts._pending_remote_post_account = None

        # The selected account is A again, but this response
        # belongs to the earlier generation.
        page._remote_posts._remote_post_loading_generation = original_generation

        page._remote_posts._on_remote_posts_loaded(stale_posts)

        assert displayed_posts == []
        assert page._remote_posts._loaded_remote_posts != stale_posts
    finally:
        page.shutdown()


def test_remote_posts_loading_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    """Current-generation results must still populate remote posts."""
    page, account, _ = _create_featured_media_test_page(qtbot)

    posts = (
        RemotePost(
            remote_id="123",
            destination=PublishingDestination.WORDPRESS,
            content="Current WordPress post",
            published_at=datetime(2026, 10, 15, 12, 0),
            status="publish",
        ),
    )

    displayed_posts = []
    monkeypatch.setattr(
        page.remote_posts_panel,
        "show_posts",
        lambda value: displayed_posts.append(value),
    )

    try:
        page._remote_posts._remote_post_loading_account = account
        page._remote_posts._remote_post_loading_generation = (
            page._remote_posts._remote_posts_generation
        )
        page._remote_posts._pending_remote_post_account = None

        page._remote_posts._on_remote_posts_loaded(posts)

        assert displayed_posts == [posts]
        assert page._remote_posts._loaded_remote_posts == posts
        assert page._remote_posts._loaded_remote_posts_account == account
    finally:
        page.shutdown()


def test_remote_posts_loading_error_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    """Current-generation loading errors must remain visible."""
    page, account, _ = _create_featured_media_test_page(qtbot)

    errors = []
    monkeypatch.setattr(
        page.remote_posts_panel,
        "show_error",
        lambda message: errors.append(message),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_posts._remote_post_loading_account = account
        page._remote_posts._remote_post_loading_generation = (
            page._remote_posts._remote_posts_generation
        )
        page._remote_posts._pending_remote_post_account = None

        page._remote_posts._on_remote_posts_error("WordPress request failed")

        assert errors == ["WordPress posts could not be retrieved."]
    finally:
        page.shutdown()

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Post retrieval failed'
    assert notification.source == "posts"
    assert notification.technical_details is None
    assert notification.message


def test_remote_posts_loading_finished_clears_generation(
    qtbot,
    monkeypatch,
):
    """Finishing a load must discard its request-generation state."""
    page, account, _ = _create_featured_media_test_page(qtbot)

    next_load_calls = []
    monkeypatch.setattr(
        page._remote_posts,
        "_start_remote_post_loading",
        lambda: next_load_calls.append(True),
    )

    try:
        page._remote_posts._remote_post_loading_account = account
        page._remote_posts._remote_post_loading_generation = (
            page._remote_posts._remote_posts_generation
        )

        page._remote_posts._on_remote_post_loading_finished()

        assert page._remote_posts._remote_post_loading_account is None
        assert page._remote_posts._remote_post_loading_generation is None
        assert next_load_calls == [True]
    finally:
        page.shutdown()


def test_remote_media_loading_ignores_reselected_same_account(
    qtbot,
    monkeypatch,
):
    """Old media results must not update a picker after A -> B -> A."""
    page, account, _ = _create_featured_media_test_page(qtbot)

    dialog = _open_test_media_dialog(page, account)
    displayed_media = []

    monkeypatch.setattr(
        dialog,
        "show_media",
        lambda media: displayed_media.append(media),
    )

    try:
        # Media loading started during the original A session.
        original_generation = page._remote_posts._remote_posts_generation
        page._remote_media._remote_media_loading_generation = original_generation

        # Simulate leaving A and returning to A.
        # The account and post IDs are the same, but the
        # original media request belongs to an older session.
        page._remote_posts._remote_posts_generation += 2

        page._remote_media._on_remote_media_loaded(())

        assert displayed_media == []
    finally:
        page.shutdown()


def test_remote_media_loading_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    """Current-generation media results must reach the picker."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    displayed_media = []
    monkeypatch.setattr(
        dialog,
        "show_media",
        lambda media: displayed_media.append(media),
    )

    try:
        assert page._remote_media._remote_media_loading_generation == (
            page._remote_posts._remote_posts_generation
        )

        page._remote_media._on_remote_media_loaded(())

        assert displayed_media == [()]
    finally:
        page.shutdown()


def test_remote_media_error_accepts_current_generation(qtbot):
    """Current-generation media errors must reach the picker."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        assert page._remote_media._remote_media_loading_generation == (
            page._remote_posts._remote_posts_generation
        )

        page._remote_media._on_remote_media_error("WordPress media request failed")

        assert (
            "WordPress media could not be retrieved."
            in dialog.status_label.text()
        )
    finally:
        page.shutdown()

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Media retrieval failed'
    assert notification.source == "posts"
    assert notification.technical_details is None
    assert notification.message


def test_remote_media_dialog_finished_clears_generation(qtbot):
    """Closing the picker must discard its request generation."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    _open_test_media_dialog(page, account)

    try:
        assert page._remote_media._remote_media_loading_generation == (
            page._remote_posts._remote_posts_generation
        )

        page._remote_media._on_remote_media_dialog_finished(0)

        assert page._remote_media._remote_media_dialog is None
        assert page._remote_media._remote_media_loading_account is None
        assert page._remote_media._remote_media_loading_generation is None
        assert page._remote_media._remote_media_selected_post_id is None
    finally:
        page.shutdown()


def test_remote_media_loading_finished_preserves_open_dialog_state(qtbot):
    """Worker cleanup must not invalidate an open media picker."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    try:
        original_generation = page._remote_media._remote_media_loading_generation
        original_post_id = page._remote_media._remote_media_selected_post_id

        assert original_generation == page._remote_posts._remote_posts_generation
        assert page._remote_media._remote_media_loading_account == account

        page._remote_media._on_remote_media_loading_finished()

        assert page._remote_media._remote_media_dialog is dialog
        assert page._remote_media._remote_media_loading_account == account
        assert page._remote_media._remote_media_loading_generation == original_generation
        assert page._remote_media._remote_media_selected_post_id == original_post_id
    finally:
        page.shutdown()


def test_remote_media_loading_finished_clears_closed_dialog_state(qtbot):
    """Late worker completion must not restore a closed picker session."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    _open_test_media_dialog(page, account)

    try:
        assert page._remote_media._remote_media_loading_account == account
        assert page._remote_media._remote_media_loading_generation is not None

        # The user closes the picker before worker completion.
        page._remote_media._on_remote_media_dialog_finished(0)

        assert page._remote_media._remote_media_dialog is None

        # A delayed worker-finished signal arrives afterward.
        page._remote_media._on_remote_media_loading_finished()

        assert page._remote_media._remote_media_dialog is None
        assert page._remote_media._remote_media_loading_account is None
        assert page._remote_media._remote_media_loading_generation is None
        assert page._remote_media._remote_media_selected_post_id is None
    finally:
        page.shutdown()


def test_remote_media_loading_ignores_callback_after_shutdown(
    qtbot,
    monkeypatch,
):
    """Media results must not update a picker after page shutdown."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    displayed_media = []
    monkeypatch.setattr(
        dialog,
        "show_media",
        lambda media: displayed_media.append(media),
    )

    try:
        page.shutdown()

        # Simulate a delayed worker callback after shutdown.
        page._remote_media._on_remote_media_loaded(())

        assert displayed_media == []
        assert page._remote_media._remote_media_loading_shutting_down is True
    finally:
        page.shutdown()


def test_remote_media_error_ignored_after_shutdown(
    qtbot,
    monkeypatch,
):
    """Media errors must not update a picker after page shutdown."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    displayed_errors = []
    monkeypatch.setattr(
        dialog,
        "show_error",
        lambda message: displayed_errors.append(message),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page.shutdown()

        # Simulate a delayed worker error after shutdown.
        page._remote_media._on_remote_media_error("WordPress media request failed")

        assert displayed_errors == []
        assert page._remote_media._remote_media_loading_shutting_down is True
    finally:
        page.shutdown()

    assert received == []


def test_remote_media_picker_cannot_reopen_while_loading(
    qtbot,
    monkeypatch,
):
    """A closed picker cannot reopen while its worker is running."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    _open_test_media_dialog(page, account)

    class RunningMediaController:
        is_running = True

    try:
        # Simulate closing the first picker.
        page._remote_media._on_remote_media_dialog_finished(0)

        assert page._remote_media._remote_media_dialog is None

        # Simulate the original media request still running.
        monkeypatch.setattr(
            page._remote_media,
            "_remote_media_loading_controller",
            RunningMediaController(),
        )

        page._remote_media.browse()

        # No second picker should have been created.
        assert page._remote_media._remote_media_dialog is None
    finally:
        # Restore the original controller before shutdown.
        monkeypatch.undo()
        page.shutdown()


def test_remote_media_picker_state_cleared_before_reopening(qtbot):
    """A completed request must not retain a closed picker session."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    _open_test_media_dialog(page, account)

    try:
        assert page._remote_media._remote_media_loading_account == account
        assert page._remote_media._remote_media_loading_generation is not None

        # Close the original picker.
        page._remote_media._on_remote_media_dialog_finished(0)

        # The original worker finishes afterward.
        page._remote_media._on_remote_media_loading_finished()

        assert page._remote_media._remote_media_dialog is None
        assert page._remote_media._remote_media_loading_account is None
        assert page._remote_media._remote_media_loading_generation is None
        assert page._remote_media._remote_media_selected_post_id is None

        # Simulate starting a new picker session.
        new_dialog = _open_test_media_dialog(page, account)

        assert page._remote_media._remote_media_dialog is new_dialog
        assert page._remote_media._remote_media_loading_account == account
        assert page._remote_media._remote_media_loading_generation == (
            page._remote_posts._remote_posts_generation
        )
    finally:
        page.shutdown()


def test_remote_media_results_ignored_after_dialog_closes(
    qtbot,
    monkeypatch,
):
    """Results arriving after picker closure must be ignored."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    displayed_media = []
    monkeypatch.setattr(
        dialog,
        "show_media",
        lambda media: displayed_media.append(media),
    )

    try:
        page._remote_media._on_remote_media_dialog_finished(0)
        page._remote_media._on_remote_media_loaded(())

        assert displayed_media == []
        assert page._remote_media._remote_media_dialog is None
    finally:
        page.shutdown()


def test_remote_media_errors_ignored_after_dialog_closes(
    qtbot,
    monkeypatch,
):
    """Errors arriving after picker closure must be ignored."""
    page, account, _ = _create_featured_media_test_page(qtbot)
    dialog = _open_test_media_dialog(page, account)

    displayed_errors = []
    monkeypatch.setattr(
        dialog,
        "show_error",
        lambda message: displayed_errors.append(message),
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_media._on_remote_media_dialog_finished(0)
        page._remote_media._on_remote_media_error("Delayed media error")

        assert displayed_errors == []
        assert page._remote_media._remote_media_dialog is None
    finally:
        page.shutdown()

    assert received == []


def test_post_operation_notification_is_credential_safe(qtbot):
    page, account, _ = _create_featured_media_test_page(qtbot)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_editing._remote_post_updating_account = account
        page._remote_editing._remote_post_updating_generation = (
            page._remote_posts._remote_posts_generation
        )

        page._remote_editing._on_remote_post_update_error(
            "Sensitive remote error: secret-token"
        )

        assert len(received) == 1
        notification = received[0]

        assert notification.severity == NotificationSeverity.ERROR
        assert notification.title == "Post update failed"
        assert notification.message == (
            "The WordPress post could not be updated."
        )
        assert notification.source == "posts"
        assert notification.technical_details is None
        assert "secret-token" not in notification.message
        assert "secret-token" not in page.remote_posts_panel.status_label.text()
        assert page.remote_posts_panel.status_label.text() == (
            "The WordPress post could not be updated."
        )
        assert account.name not in notification.message
    finally:
        page.shutdown()
