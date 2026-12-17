"""Basic structure and account selection tests for PostsPage."""

import pytest

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QWidget

from socialflow.ui.icons import get_icon
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.views.posts_page import PostsPage
from socialflow.modules.posts.components.publish_status import PublishStatus
from tests.modules.posts.views.posts_page_helpers import (
    InMemoryAccountRepository,
    create_list_recent_publications,
    create_posts_page,
    create_publication_id_generator,
    create_tag_services,
)


def test_posts_page_is_widget(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    assert isinstance(page, QWidget)


def test_posts_page_contains_post_editor(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    assert isinstance(page.post_editor, PostEditor)


def test_posts_page_contains_publish_status(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    assert isinstance(page.publish_status, PublishStatus)


def test_posts_page_loads_configured_accounts(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    assert len(page.post_editor.destination_selector._checkboxes) == 1
    assert (
        page.post_editor.destination_selector._checkboxes[0].text()
        == "Main Facebook (Facebook)"
    )


def test_posts_page_refreshes_configured_accounts(qtbot) -> None:
    repository = InMemoryAccountRepository()

    list_tags, create_tag = create_tag_services()

    page = PostsPage(
        publish_post=PublishPost(
            publisher_router=PublisherRouter({}),
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )
    qtbot.addWidget(page)

    assert page.post_editor.selected_accounts() == ()
    assert len(page.post_editor.destination_selector._checkboxes) == 0

    repository.add(
        Account(
            name="Main WordPress",
            destination=PublishingDestination.WORDPRESS,
        )
    )

    page.refresh_accounts()

    assert len(page.post_editor.destination_selector._checkboxes) == 1
    assert (
        page.post_editor.destination_selector._checkboxes[0].text()
        == "Main WordPress (WordPress)"
    )


def test_posts_page_has_three_sub_tabs(qtbot) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    assert page.posts_tabs.count() == 3

    assert page.posts_tabs.tabText(0) == "Create Post"
    assert page.posts_tabs.tabText(1) == "My Posts"
    assert page.posts_tabs.tabText(2) == "Trash"

    assert page.posts_tabs.widget(0) is page.create_post_view
    assert page.posts_tabs.widget(1) is page.my_posts_view
    assert page.posts_tabs.widget(2) is page.trash_view

    assert page.posts_tabs.currentWidget() is page.create_post_view

@pytest.mark.parametrize(
    ("button_name", "icon_name", "text"),
    (
        ("new_post_button", "plus", "New Post"),
        ("retry_failed_button", "retry", "Retry Failed"),
    ),
)
def test_posts_page_action_button_icons(
    qtbot,
    button_name: str,
    icon_name: str,
    text: str,
) -> None:
    page = create_posts_page()
    qtbot.addWidget(page)

    button = getattr(page, button_name)
    size = QSize(18, 18)

    assert button.text() == text
    assert button.iconSize() == size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon(icon_name).pixmap(size).toImage()
    )