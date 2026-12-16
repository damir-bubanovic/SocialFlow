"""PostsPage tags tests."""

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_tags import ListTags
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.tag import Tag
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.posts_page import PostsPage
from threading import Event
from unittest.mock import Mock
from socialflow.modules.posts.services.list_remote_tags import ListRemoteTags
from socialflow.modules.posts.models.remote_tag import RemoteTag
from tests.modules.posts.views.posts_page_helpers import (
    AccountTagProvider,
    InMemoryAccountRepository,
    create_list_recent_publications,
    create_posts_page,
    create_publication_id_generator,
)


def test_posts_page_loads_tags_for_selected_account(qtbot) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    provider = AccountTagProvider(
        {
            account: (
                Tag(name="SocialFlow"),
                Tag(name="Python"),
            ),
        }
    )

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="SocialFlow"),
        Tag(name="Python"),
    )


def test_posts_page_combines_unique_tags_from_selected_accounts(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    provider = AccountTagProvider(
        {
            facebook: (
                Tag(name="SocialFlow"),
                Tag(name="Python"),
            ),
            wordpress: (
                Tag(name="Python"),
                Tag(name="WordPress"),
            ),
        }
    )

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    page.post_editor.destination_selector._checkboxes[1].setChecked(
        True
    )

    qtbot.waitUntil(
        lambda: page.post_editor.tag_selector.available_tags()
                == (
                    Tag(name="SocialFlow"),
                    Tag(name="Python"),
                    Tag(name="WordPress"),
                ),
        timeout=5000,
    )
    qtbot.waitUntil(
        lambda: not page._available_tags._tag_loading_controller.is_running,
        timeout=5000,
    )

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="SocialFlow"),
        Tag(name="Python"),
        Tag(name="WordPress"),
    )


def test_posts_page_refreshes_tags_when_account_is_deselected(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    provider = AccountTagProvider(
        {
            facebook: (
                Tag(name="FacebookTag"),
            ),
            wordpress: (
                Tag(name="WordPressTag"),
            ),
        }
    )

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    facebook_checkbox = (
        page.post_editor.destination_selector._checkboxes[0]
    )
    wordpress_checkbox = (
        page.post_editor.destination_selector._checkboxes[1]
    )

    facebook_checkbox.setChecked(True)
    wordpress_checkbox.setChecked(True)

    qtbot.waitUntil(
        lambda: page.post_editor.tag_selector.available_tags()
                == (
                    Tag(name="FacebookTag"),
                    Tag(name="WordPressTag"),
                ),
        timeout=5000,
    )
    qtbot.waitUntil(
        lambda: not page._available_tags._tag_loading_controller.is_running,
        timeout=5000,
    )

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="FacebookTag"),
        Tag(name="WordPressTag"),
    )

    facebook_checkbox.setChecked(False)

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="WordPressTag"),
    )


def test_posts_page_creates_new_tag_for_selected_account(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    provider = AccountTagProvider({account: ()})

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    page.post_editor.tag_selector.tag_input.setText("SocialFlow")
    page.post_editor.tag_selector.add_button.click()

    assert provider.created_tags == [
        (
            account,
            Tag(name="SocialFlow"),
        ),
    ]

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="SocialFlow"),
    )


def test_posts_page_creates_new_tag_for_all_selected_accounts(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(facebook)
    repository.add(wordpress)

    provider = AccountTagProvider(
        {
            facebook: (),
            wordpress: (),
        }
    )

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    page.post_editor.destination_selector._checkboxes[1].setChecked(
        True
    )

    page.post_editor.tag_selector.tag_input.setText("SocialFlow")
    page.post_editor.tag_selector.add_button.click()

    assert provider.created_tags == [
        (
            facebook,
            Tag(name="SocialFlow"),
        ),
        (
            wordpress,
            Tag(name="SocialFlow"),
        ),
    ]

    qtbot.waitUntil(
        lambda: page.post_editor.tag_selector.available_tags()
                == (Tag(name="SocialFlow"),),
        timeout=5000,
    )

    qtbot.waitUntil(
        lambda: not page._available_tags._tag_loading_controller.is_running,
        timeout=5000,
    )

    assert page.post_editor.tag_selector.available_tags() == (
        Tag(name="SocialFlow"),
    )

    page.shutdown()


def test_posts_page_ignores_tags_without_active_loading_account(
    qtbot,
) -> None:
    """Ignore background results when no account owns the request."""
    page = create_posts_page()
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    assert page._available_tags._tag_loading_account is None

    page._available_tags._tag_loading_controller.tags_ready.emit(
        (Tag(name="Unexpected"),)
    )

    assert page.post_editor.tag_selector.available_tags() == ()


def test_posts_page_ignores_tags_after_account_deselection(
    qtbot,
) -> None:
    """Do not display results for an account that was deselected."""
    page = create_posts_page()
    qtbot.addWidget(page)

    checkbox = page.post_editor.destination_selector._checkboxes[0]
    checkbox.setChecked(True)

    account = page.post_editor.selected_accounts()[0]
    page._available_tags._tag_loading_account = account

    checkbox.setChecked(False)

    page._available_tags._tag_loading_controller.tags_ready.emit(
        (Tag(name="StaleTag"),)
    )

    assert page.post_editor.tag_selector.available_tags() == ()


def test_posts_page_loads_queued_wordpress_tags_in_background(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    expected_tags = (
        Tag(name="Python"),
        Tag(name="WordPress"),
    )
    provider = AccountTagProvider({account: expected_tags})

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    with qtbot.waitSignal(
            page._available_tags._tag_loading_controller.finished,
            timeout=5000,
    ):
        page.post_editor.destination_selector._checkboxes[0].setChecked(
            True
        )

    assert page.post_editor.tag_selector.available_tags() == expected_tags
    assert page._available_tags._pending_tag_accounts == []
    assert not page._available_tags._tag_loading_controller.is_running

    page.shutdown()


def test_posts_page_starts_wordpress_tag_loading_automatically(
    qtbot,
) -> None:
    """Selecting WordPress must start background tag loading."""
    repository = InMemoryAccountRepository()
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    expected_tags = (
        Tag(name="Python"),
        Tag(name="WordPress"),
    )
    provider = AccountTagProvider({account: expected_tags})

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(provider),
        create_tag=CreateTag(provider),
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    try:
        with qtbot.waitSignal(
            page._available_tags._tag_loading_controller.finished,
            timeout=5000,
        ):
            page.post_editor.destination_selector._checkboxes[0].setChecked(
                True
            )

        assert page.post_editor.tag_selector.available_tags() == expected_tags
        assert not page._available_tags._tag_loading_controller.is_running
    finally:
        page.shutdown()


def test_posts_page_shutdown_prevents_queued_tag_loading(qtbot) -> None:
    """Shutdown must clear pending requests and prevent new workers."""
    page = create_posts_page()
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(True)
    account = page.post_editor.selected_accounts()[0]
    page._available_tags._pending_tag_accounts.append(account)

    assert page._available_tags._pending_tag_accounts == [account]

    page.shutdown()

    assert page._available_tags._tag_loading_shutting_down
    assert page._available_tags._pending_tag_accounts == []

    page._available_tags._start_next_tag_loading()

    assert not page._available_tags._tag_loading_controller.is_running
    assert page._available_tags._tag_loading_controller._thread is None


def create_remote_tag_posts_page(
    accounts: tuple[Account, ...],
    list_remote_tags: Mock,
) -> PostsPage:
    """Create a PostsPage with remote-tag loading enabled."""
    repository = InMemoryAccountRepository()

    for account in accounts:
        repository.add(account)

    tag_provider = AccountTagProvider({
        account: ()
        for account in accounts
    })

    return PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=ListTags(tag_provider),
        create_tag=CreateTag(tag_provider),
        list_recent_publications=create_list_recent_publications(),
        list_remote_tags=list_remote_tags,
    )


def test_posts_page_loads_remote_tags_for_selected_wordpress_account(
    qtbot,
) -> None:
    """Retrieve remote tag IDs and names in the background."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    expected_tags = (
        RemoteTag(remote_id=12, name="Python"),
        RemoteTag(remote_id=34, name="SocialFlow"),
    )

    list_remote_tags = Mock(spec=ListRemoteTags)
    list_remote_tags.execute.return_value = expected_tags

    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    try:
        page.post_editor.destination_selector._checkboxes[0].setChecked(
            True
        )

        qtbot.waitUntil(
            lambda: (
                page._remote_tags._loaded_remote_tags_account == account
                and page._remote_tags._loaded_remote_tags == expected_tags
            ),
            timeout=5000,
        )

        qtbot.waitUntil(
            lambda: not page._remote_tags._remote_tag_loading_controller.is_running,
            timeout=5000,
        )

        assert page._remote_tags._remote_tags_error is None
        list_remote_tags.execute.assert_called_once_with(account)
    finally:
        page.shutdown()


def test_posts_page_ignores_outdated_remote_tag_results(
    qtbot,
) -> None:
    """A previous account's tags must not replace current tags."""
    first_account = Account(
        name="First WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second_account = Account(
        name="Second WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    first_started = Event()
    release_first = Event()

    first_tags = (
        RemoteTag(remote_id=11, name="Outdated"),
    )
    second_tags = (
        RemoteTag(remote_id=22, name="Current"),
    )

    def retrieve_tags(account: Account) -> tuple[RemoteTag, ...]:
        if account == first_account:
            first_started.set()

            if not release_first.wait(timeout=5):
                raise TimeoutError("First tag request was not released")

            return first_tags

        return second_tags

    list_remote_tags = Mock(spec=ListRemoteTags)
    list_remote_tags.execute.side_effect = retrieve_tags

    page = create_remote_tag_posts_page(
        (first_account, second_account),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    try:
        selector = page.post_editor.destination_selector
        first_checkbox = selector._checkboxes[0]
        second_checkbox = selector._checkboxes[1]

        first_checkbox.setChecked(True)
        qtbot.waitUntil(first_started.is_set, timeout=5000)

        first_checkbox.setChecked(False)
        second_checkbox.setChecked(True)

        assert page.post_editor.selected_accounts() == (
            second_account,
        )

        release_first.set()

        qtbot.waitUntil(
            lambda: (
                page._remote_tags._loaded_remote_tags_account == second_account
                and page._remote_tags._loaded_remote_tags == second_tags
            ),
            timeout=5000,
        )

        qtbot.waitUntil(
            lambda: not page._remote_tags._remote_tag_loading_controller.is_running,
            timeout=5000,
        )

        assert page._remote_tags._loaded_remote_tags != first_tags
        assert list_remote_tags.execute.call_count == 2
    finally:
        release_first.set()
        page.shutdown()


def test_posts_page_stores_remote_tag_loading_error(
    qtbot,
) -> None:
    """Store retrieval errors without modifying publishing tags."""
    account = Account(
        name="WordPress Error Test",
        destination=PublishingDestination.WORDPRESS,
    )

    list_remote_tags = Mock(spec=ListRemoteTags)
    list_remote_tags.execute.side_effect = RuntimeError(
        "WordPress tags unavailable"
    )

    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    try:
        page.post_editor.destination_selector._checkboxes[0].setChecked(
            True
        )

        qtbot.waitUntil(
            lambda: (
                page._remote_tags._remote_tags_error
                == "WordPress tags could not be retrieved."
            ),
            timeout=5000,
        )

        assert page._remote_tags._loaded_remote_tags == ()
        assert page._remote_tags._loaded_remote_tags_account is None
        assert page.post_editor.tag_selector.available_tags() == ()

        list_remote_tags.execute.assert_called_once_with(account)
    finally:
        page.shutdown()


def test_posts_page_shutdown_prevents_remote_tag_loading(
    qtbot,
) -> None:
    """Shutdown clears queued requests and prevents new workers."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    list_remote_tags = Mock(spec=ListRemoteTags)

    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    controller = page._remote_tags._remote_tag_loading_controller
    assert controller is not None

    page._remote_tags._pending_remote_tag_account = account

    page.shutdown()

    assert page._remote_tags._remote_tag_loading_shutting_down
    assert page._remote_tags._pending_remote_tag_account is None
    assert page._remote_tags._loaded_remote_tags == ()
    assert page._remote_tags._loaded_remote_tags_account is None

    page._remote_tags.refresh()
    page._remote_tags._start_remote_tag_loading()

    assert not controller.is_running
    list_remote_tags.execute.assert_not_called()


def test_switching_wordpress_accounts_clears_visible_remote_tag_names(
    qtbot,
) -> None:
    """Old account tag names disappear before new tags finish loading."""
    first_account = Account(
        name="First WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second_account = Account(
        name="Second WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    first_tags = (
        RemoteTag(remote_id=11, name="First Account Tag"),
    )
    second_tags = (
        RemoteTag(remote_id=22, name="Second Account Tag"),
    )

    second_started = Event()
    release_second = Event()

    def retrieve_tags(account: Account) -> tuple[RemoteTag, ...]:
        if account == first_account:
            return first_tags

        second_started.set()

        if not release_second.wait(timeout=5):
            raise TimeoutError("Second tag request was not released")

        return second_tags

    list_remote_tags = Mock(spec=ListRemoteTags)
    list_remote_tags.execute.side_effect = retrieve_tags

    page = create_remote_tag_posts_page(
        (first_account, second_account),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    try:
        account_selector = page.post_editor.destination_selector
        first_checkbox = account_selector._checkboxes[0]
        second_checkbox = account_selector._checkboxes[1]

        first_checkbox.setChecked(True)

        qtbot.waitUntil(
            lambda: page._remote_tags._loaded_remote_tags_account == first_account,
            timeout=5000,
        )

        tag_selector = page.remote_posts_panel.remote_tag_selector

        assert tag_selector.available_tags() == first_tags
        assert tag_selector.tags_list.item(0).text() == (
            "First Account Tag"
        )

        first_checkbox.setChecked(False)
        second_checkbox.setChecked(True)

        # The previous account's names must disappear immediately,
        # before the second request finishes.
        assert tag_selector.available_tags() == ()
        assert page._remote_tags._loaded_remote_tags_account is None

        qtbot.waitUntil(second_started.is_set, timeout=5000)

        assert tag_selector.available_tags() == ()

        release_second.set()

        qtbot.waitUntil(
            lambda: (
                page._remote_tags._loaded_remote_tags_account == second_account
                and tag_selector.available_tags() == second_tags
            ),
            timeout=5000,
        )

        assert tag_selector.tags_list.count() == 1
        assert tag_selector.tags_list.item(0).text() == (
            "Second Account Tag"
        )

    finally:
        release_second.set()
        page.shutdown()


def test_remote_tags_loading_ignores_reselected_same_account(
    qtbot,
    monkeypatch,
):
    """Old tag results must not update a newly selected A session."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    list_remote_tags = Mock(spec=ListRemoteTags)
    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    stale_tags = (
        RemoteTag(remote_id=999, name="Outdated tag"),
    )

    displayed_tags = []
    monkeypatch.setattr(
        page,
        "_selected_wordpress_account",
        lambda: account,
    )
    monkeypatch.setattr(
        page.remote_posts_panel,
        "set_available_remote_tags",
        lambda tags: displayed_tags.append(tags),
    )

    try:
        # The original request belongs to an earlier A session.
        page._remote_tags._remote_tag_loading_account = account
        page._remote_tags._remote_tag_loading_generation = 1

        # Simulate A -> B -> A, with no pending request
        # at the moment the old callback arrives.
        page._remote_tags._remote_tags_generation = 3
        page._remote_tags._pending_remote_tag_account = None

        page._remote_tags._on_remote_tags_loaded(stale_tags)

        assert displayed_tags == []
        assert page._remote_tags._loaded_remote_tags != stale_tags
        assert page._remote_tags._loaded_remote_tags_account is None
    finally:
        page.shutdown()


def test_remote_tags_loading_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    """Current-generation tag results must update the editor."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    list_remote_tags = Mock(spec=ListRemoteTags)
    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    tags = (
        RemoteTag(remote_id=12, name="Python"),
        RemoteTag(remote_id=34, name="News"),
    )

    displayed_tags = []
    monkeypatch.setattr(
        page,
        "_selected_wordpress_account",
        lambda: account,
    )
    monkeypatch.setattr(
        page.remote_posts_panel,
        "set_available_remote_tags",
        lambda value: displayed_tags.append(value),
    )

    try:
        page._remote_tags._remote_tag_loading_account = account
        page._remote_tags._remote_tag_loading_generation = (
            page._remote_tags._remote_tags_generation
        )
        page._remote_tags._pending_remote_tag_account = None

        page._remote_tags._on_remote_tags_loaded(tags)

        assert displayed_tags == [tags]
        assert page._remote_tags._loaded_remote_tags == tags
        assert page._remote_tags._loaded_remote_tags_account == account
    finally:
        page.shutdown()


def test_remote_tags_loading_error_accepts_current_generation(
    qtbot,
    monkeypatch,
):
    """Current-generation tag-loading errors must be reported."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    list_remote_tags = Mock(spec=ListRemoteTags)
    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    try:
        page._remote_tags._remote_tag_loading_account = account
        page._remote_tags._remote_tag_loading_generation = (
            page._remote_tags._remote_tags_generation
        )
        page._remote_tags._pending_remote_tag_account = None

        monkeypatch.setattr(
            page,
            "_selected_wordpress_account",
            lambda: account,
        )

        page._remote_tags._on_remote_tags_error("WordPress tag request failed")

        assert page._remote_tags._remote_tags_error == "WordPress tags could not be retrieved."
        assert page._remote_tags._loaded_remote_tags == ()
        assert page._remote_tags._loaded_remote_tags_account is None
    finally:
        page.shutdown()

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Tag retrieval failed'
    assert notification.source == "posts"
    assert notification.technical_details is None
    assert notification.message


def test_remote_tags_loading_finished_clears_generation(
    qtbot,
    monkeypatch,
):
    """Completing a tag request clears its generation state."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    list_remote_tags = Mock(spec=ListRemoteTags)
    page = create_remote_tag_posts_page(
        (account,),
        list_remote_tags,
    )
    qtbot.addWidget(page)

    next_load_calls = []
    monkeypatch.setattr(
        page._remote_tags,
        "_start_remote_tag_loading",
        lambda: next_load_calls.append(True),
    )

    try:
        page._remote_tags._remote_tag_loading_account = account
        page._remote_tags._remote_tag_loading_generation = (
            page._remote_tags._remote_tags_generation
        )

        page._remote_tags._on_remote_tag_loading_finished()

        assert page._remote_tags._remote_tag_loading_account is None
        assert page._remote_tags._remote_tag_loading_generation is None
        assert next_load_calls == [True]
    finally:
        page.shutdown()


def test_general_tags_ignore_reselected_account_session(qtbot):
    """An old A request must not populate tags after A -> off -> A."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        checkbox = page.post_editor.destination_selector._checkboxes[0]
        checkbox.setChecked(True)

        account = page.post_editor.selected_accounts()[0]

        # Simulate a request started in the original account session.
        page._available_tags._tag_loading_account = account

        # Leave and re-enter the same account selection.
        checkbox.setChecked(False)
        checkbox.setChecked(True)

        page._available_tags._on_tags_loaded((Tag(name="StaleTag"),))

        assert (
            Tag(name="StaleTag")
            not in page.post_editor.tag_selector.available_tags()
        )
        assert (
            account.id not in page._available_tags._loaded_tags_by_account
            or Tag(name="StaleTag")
            not in page._available_tags._loaded_tags_by_account[account.id]
        )
    finally:
        page.shutdown()


def test_general_tags_accept_current_account_session(qtbot):
    """A valid result must populate tags for the selected account."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        checkbox = page.post_editor.destination_selector._checkboxes[0]
        checkbox.setChecked(True)

        account = page.post_editor.selected_accounts()[0]
        page._available_tags._tag_loading_account = account
        page._available_tags._tag_loading_generation = page._available_tags._tags_generation

        expected_tags = (Tag(name="CurrentTag"),)

        page._available_tags._on_tags_loaded(expected_tags)

        assert page._available_tags._loaded_tags_by_account[account.id] == expected_tags
        assert (
            Tag(name="CurrentTag")
            in page.post_editor.tag_selector.available_tags()
        )
    finally:
        page.shutdown()


def test_general_tags_ignore_results_after_shutdown(qtbot):
    """Tag callbacks must not update editor state after shutdown."""
    page = create_posts_page()
    qtbot.addWidget(page)

    checkbox = page.post_editor.destination_selector._checkboxes[0]
    checkbox.setChecked(True)

    account = page.post_editor.selected_accounts()[0]
    page._available_tags._tag_loading_account = account
    page._available_tags._tag_loading_generation = page._available_tags._tags_generation

    try:
        page.shutdown()

        page._available_tags._on_tags_loaded((Tag(name="LateTag"),))

        assert Tag(name="LateTag") not in (
            page.post_editor.tag_selector.available_tags()
        )
        assert Tag(name="LateTag") not in (
            page._available_tags._loaded_tags_by_account.get(account.id, ())
        )
    finally:
        page.shutdown()


def test_general_tags_finished_clears_loading_generation(qtbot):
    """Finishing a tag request clears its account and generation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._available_tags._pending_tag_accounts.clear()
        page._available_tags._tag_loading_account = None
        page._available_tags._tag_loading_generation = page._available_tags._tags_generation

        page._available_tags._on_tag_loading_finished()

        assert page._available_tags._tag_loading_account is None
        assert page._available_tags._tag_loading_generation is None
    finally:
        page.shutdown()


def test_general_tags_queue_uses_current_generation(qtbot, monkeypatch):
    """A queued account starts with the latest selection generation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        checkbox = page.post_editor.destination_selector._checkboxes[0]
        checkbox.setChecked(True)

        account = page.post_editor.selected_accounts()[0]

        # Represent an old request that has become outdated.
        page._available_tags._tag_loading_account = account
        page._available_tags._tag_loading_generation = page._available_tags._tags_generation - 1

        # Queue a fresh request for the currently selected account.
        page._available_tags._pending_tag_accounts[:] = [account]
        page._available_tags._loaded_tags_by_account.pop(account.id, None)

        started_accounts = []

        monkeypatch.setattr(
            page._available_tags._tag_loading_controller,
            "start",
            lambda selected_account: started_accounts.append(
                selected_account
            ),
        )

        page._available_tags._on_tag_loading_finished()

        assert started_accounts == [account]
        assert page._available_tags._tag_loading_account == account
        assert page._available_tags._tag_loading_generation == page._available_tags._tags_generation
    finally:
        page.shutdown()


def test_wordpress_tags_created_ignored_without_active_workflow(qtbot):
    """A stray success callback must not mark creation complete."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None

        page._wordpress_tag_preparation._on_wordpress_tags_created(())

        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is False
    finally:
        page.shutdown()


def test_wordpress_tag_creation_error_ignored_without_active_workflow(qtbot):
    """A stray error must not change the idle publishing state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        original_status = page.publish_status.text()

        page._wordpress_tag_preparation._on_wordpress_tag_creation_error("Delayed creation error")

        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._wordpress_tag_creation_failed is False
        assert page.publish_status.text() == original_status
    finally:
        page.shutdown()


def test_wordpress_tags_created_ignored_after_cancellation(qtbot):
    """A late success callback must not revive cancelled creation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        page._wordpress_tag_preparation._on_wordpress_tags_created(())

        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is False
        assert page._wordpress_tag_preparation._wordpress_tag_creation_failed is False
    finally:
        page.shutdown()


def test_wordpress_tag_creation_error_ignored_after_cancellation(qtbot):
    """A late error must not overwrite cancelled workflow state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()
        original_status = page.publish_status.text()

        page._wordpress_tag_preparation._on_wordpress_tag_creation_error("Delayed creation error")

        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._wordpress_tag_creation_failed is False
        assert page.publish_status.text() == original_status
    finally:
        page.shutdown()


def test_wordpress_tags_created_accepted_during_active_workflow(qtbot):
    """A successful creation callback is accepted during preparation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]

        page._wordpress_tag_preparation._pending_publish_request = object()
        page._wordpress_tag_preparation._preparing_wordpress_account = account

        page._wordpress_tag_preparation._on_wordpress_tags_created(())

        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is True
        assert page._wordpress_tag_preparation._wordpress_tag_creation_failed is False
    finally:
        page.shutdown()


def test_wordpress_tag_creation_error_handled_during_active_workflow(qtbot):
    """A creation error is reported and cancels active preparation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]

        page._wordpress_tag_preparation._pending_publish_request = object()
        page._wordpress_tag_preparation._preparing_wordpress_account = account

        page._wordpress_tag_preparation._on_wordpress_tag_creation_error("HTTP 403")

        assert page.publish_status.text() == "WordPress tags could not be created."
        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None
    finally:
        page.shutdown()


def test_wordpress_tag_creation_finished_ignored_without_active_workflow(qtbot):
    """A stray finished callback must not cancel an idle workflow."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._wordpress_tag_creation_completed = True

        page._wordpress_tag_preparation._on_wordpress_tag_creation_finished()

        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is True
        assert page._wordpress_tag_preparation._pending_publish_request is None
    finally:
        page.shutdown()


def test_wordpress_tag_creation_finished_ignored_after_cancellation(qtbot):
    """A delayed finished callback must not modify cancelled state."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        page._wordpress_tag_preparation._wordpress_tag_creation_completed = True

        page._wordpress_tag_preparation._on_wordpress_tag_creation_finished()

        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is True
        assert page._wordpress_tag_preparation._pending_publish_request is None
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None
    finally:
        page.shutdown()


def test_wordpress_tag_creation_finished_accepted_during_active_workflow(qtbot):
    """An active successful creation may continue preparation."""
    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        account = page.post_editor.destination_selector._accounts[0]

        page._wordpress_tag_preparation._pending_publish_request = object()
        page._wordpress_tag_preparation._preparing_wordpress_account = account
        page._wordpress_tag_preparation._wordpress_tag_creation_completed = True

        continued = []

        original_continue = page._wordpress_tag_preparation._continue_wordpress_tag_preparation

        page._wordpress_tag_preparation._continue_wordpress_tag_preparation = (
            lambda: continued.append(True)
        )

        page._wordpress_tag_preparation._on_wordpress_tag_creation_finished()

        assert continued == [True]
        assert page._wordpress_tag_preparation._preparing_wordpress_account is None
        assert page._wordpress_tag_preparation._wordpress_tag_creation_completed is False

        page._wordpress_tag_preparation._continue_wordpress_tag_preparation = original_continue
    finally:
        page.shutdown()


def test_wordpress_creation_worker_keeps_publishing_busy_after_cancellation(
    qtbot,
    monkeypatch,
):
    """Cancellation must not hide a still-running creation worker."""
    from types import SimpleNamespace

    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        with monkeypatch.context() as patch:
            patch.setattr(
                page._wordpress_tag_preparation,
                "_wordpress_tag_creation_controller",
                SimpleNamespace(is_running=True),
            )

            assert page._wordpress_tag_preparation._pending_publish_request is None
            assert page._publishing.is_busy() is True
    finally:
        page.shutdown()


def test_wordpress_creation_idle_after_cancellation_when_workers_idle(
    qtbot,
    monkeypatch,
):
    """Cancellation releases the workflow when all workers are idle."""
    from types import SimpleNamespace

    page = create_posts_page()
    qtbot.addWidget(page)

    try:
        page._wordpress_tag_preparation._cancel_wordpress_tag_preparation()

        with monkeypatch.context() as patch:
            patch.setattr(
                page._wordpress_tag_preparation,
                "_wordpress_tag_creation_controller",
                SimpleNamespace(is_running=False),
            )
            patch.setattr(
                page._wordpress_tag_preparation,
                "_wordpress_tag_preparation_controller",
                SimpleNamespace(is_running=False),
            )
            patch.setattr(
                page._publishing,
                "_publishing_controller",
                SimpleNamespace(is_running=False),
            )

            assert page._wordpress_tag_preparation._pending_publish_request is None
            assert page._publishing.is_busy() is False
    finally:
        page.shutdown()
