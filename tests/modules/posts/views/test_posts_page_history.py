"""Publication history and editor restoration tests."""


from datetime import datetime
from uuid import UUID
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.list_recent_publications import (
    ListRecentPublications,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)
from socialflow.modules.posts.views.posts_page import PostsPage


from tests.modules.posts.views.posts_page_helpers import (
    FixedClock,
    InMemoryAccountRepository,
    RecordingPublisher,
    create_posts_page,
    create_publication,
    create_publication_id_generator,
    create_tag_services,
)


def test_posts_page_shows_history_for_selected_account(qtbot) -> None:
    account_repository = InMemoryAccountRepository()
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    account_repository.add(account)

    publication_repository = InMemoryPublicationRepository()
    publication_repository.add(
        create_publication(
            account,
            "Previous publication",
        )
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            publication_repository
        ),
    )
    qtbot.addWidget(page)

    assert page.recent_posts_panel.recent_posts_list.count() == 0

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    assert page.recent_posts_panel.recent_posts_list.count() == 1
    assert (
            page.recent_posts_panel.recent_posts_list.item(0).text()
            == (
                "06 Oct 2026 00:00 · Facebook\n"
                "Main Facebook — Previous publication"
            )
    )


def test_posts_page_clears_history_when_account_is_deselected(
    qtbot,
) -> None:
    account_repository = InMemoryAccountRepository()
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    account_repository.add(account)

    publication_repository = InMemoryPublicationRepository()
    publication_repository.add(
        create_publication(
            account,
            "Previous publication",
        )
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            publication_repository
        ),
    )
    qtbot.addWidget(page)

    checkbox = page.post_editor.destination_selector._checkboxes[0]

    checkbox.setChecked(True)

    assert page.recent_posts_panel.recent_posts_list.count() == 1

    checkbox.setChecked(False)

    assert page.recent_posts_panel.recent_posts_list.count() == 0


def test_posts_page_refreshes_history_after_successful_publish(
    qtbot,
) -> None:
    account_repository = InMemoryAccountRepository()
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    account_repository.add(account)

    publication_repository = InMemoryPublicationRepository()

    publisher = RecordingPublisher()
    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    clock = FixedClock(
        datetime(2026, 10, 6, 0, 0)
    )

    publish_post = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=publication_repository,
        clock=clock,
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=publish_post,
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            publication_repository
        ),
    )
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "New publication"
    )
    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )

    assert page.recent_posts_panel.recent_posts_list.count() == 0

    with qtbot.waitSignal(
            page.publishing_finished,
            timeout=5000,
    ):
        page.post_editor.publish_button.click()

    assert page.recent_posts_panel.recent_posts_list.count() == 1
    assert (
            page.recent_posts_panel.recent_posts_list.item(0).text()
            == (
                "06 Oct 2026 00:00 · Facebook\n"
                "Main Facebook — New publication"
            )
    )


def test_posts_page_shows_history_for_first_selected_account(
    qtbot,
) -> None:
    account_repository = InMemoryAccountRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    account_repository.add(facebook)
    account_repository.add(wordpress)

    publication_repository = InMemoryPublicationRepository()

    publication_repository.add(
        create_publication(
            facebook,
            "Facebook history",
            datetime(2026, 10, 6, 0, 0),
        )
    )
    publication_repository.add(
        create_publication(
            wordpress,
            "WordPress history",
            datetime(2026, 10, 6, 0, 1),
            publication_id=UUID(
                "22222222-2222-2222-2222-222222222222"
            ),
        )
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            publication_repository
        ),
    )
    qtbot.addWidget(page)

    page.post_editor.destination_selector._checkboxes[0].setChecked(
        True
    )
    page.post_editor.destination_selector._checkboxes[1].setChecked(
        True
    )

    qtbot.waitUntil(
        lambda: not page._available_tags._tag_loading_controller.is_running,
        timeout=5000,
    )

    page.shutdown()


def test_new_post_button_clears_editor(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    page.post_editor.text_editor.setPlainText(
        "We are publishing important news today."
    )

    page.new_post_button.click()

    assert page.post_editor.post_text() == ""
    assert page.post_editor.selected_language() is Language.CROATIAN


def test_new_post_button_resets_editor_after_selecting_history(
    qtbot,
) -> None:
    account_repository = InMemoryAccountRepository()
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    account_repository.add(account)

    publication_repository = InMemoryPublicationRepository()
    publication_repository.add(
        create_publication(
            account,
            "Previous publication",
        )
    )

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            publication_repository
        ),
    )
    qtbot.addWidget(page)

    checkbox = page.post_editor.destination_selector._checkboxes[0]
    checkbox.setChecked(True)

    history_list = page.recent_posts_panel.recent_posts_list
    assert history_list.count() == 1

    history_list.setCurrentRow(0)

    assert page.post_editor.post_text() == "Previous publication"
    assert page.post_editor.selected_language() is Language.ENGLISH

    page.new_post_button.click()

    assert page.post_editor.post_text() == ""
    assert page.post_editor.selected_language() is Language.CROATIAN
    assert page.post_editor.image_selector.selected_images() == ()
    assert page.post_editor.tag_selector.selected_tags() == ()
    assert page.post_editor.selected_accounts() == (account,)
    assert not page.post_editor.publish_button.isEnabled()

    page.post_editor.text_editor.setPlainText(
        "We are publishing important news today."
    )

    assert page.post_editor.selected_language() is Language.ENGLISH


def test_posts_page_restores_wordpress_history_metadata(
    qtbot,
    tmp_path,
) -> None:
    from socialflow.modules.posts.models.remote_category import (
        RemoteCategory,
    )
    from socialflow.modules.posts.repositories.json_publication_repository import (
        JsonPublicationRepository,
    )

    account_repository = InMemoryAccountRepository()

    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    account_repository.add(account)

    publication = Publication(
        id=PublicationId(
            UUID("12345678-1234-5678-1234-567812345678")
        ),
        account=account,
        post=Post(
            text="Previous WordPress publication",
            language=Language.ENGLISH,
            title="SocialFlow article",
            category_ids=(20,),
        ),
        published_at=datetime(2026, 10, 5, 21, 30),
    )

    file_path = tmp_path / "publications.json"

    publication_repository = JsonPublicationRepository(file_path)
    publication_repository.add(publication)

    reloaded_repository = JsonPublicationRepository(file_path)

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(account_repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=ListRecentPublications(
            reloaded_repository
        ),
    )
    qtbot.addWidget(page)

    try:
        editor = page.post_editor

        editor.destination_selector._checkboxes[0].setChecked(True)

        qtbot.waitUntil(
            lambda: not page._available_tags._tag_loading_controller.is_running,
            timeout=5000,
        )

        editor.category_selector.set_available_categories(
            (
                RemoteCategory(10, "Technology"),
                RemoteCategory(20, "Python", parent_id=10),
            )
        )

        history_list = page.recent_posts_panel.recent_posts_list

        assert history_list.count() == 1

        history_list.setCurrentRow(0)

        assert editor.post() == publication.post
        assert editor.publish_request().post == publication.post
        assert editor.selected_accounts() == (account,)

        page.new_post_button.click()

        assert editor.post().title == ""
        assert editor.post().category_ids == ()
        assert editor.post().text == ""
        assert editor.selected_accounts() == (account,)

    finally:
        page.shutdown()
