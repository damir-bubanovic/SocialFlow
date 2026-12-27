"""PostEditor wordpress tests."""

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.components.remote_category_selector import (
    RemoteCategorySelector,
)

from tests.modules.posts.views.post_editor_helpers import (
    create_facebook_account,
)


def test_wordpress_title_is_required_for_publishing(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    wordpress_account = Account(
        name="WordPress Test",
        destination=PublishingDestination.WORDPRESS,
    )

    editor.set_accounts((wordpress_account,))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Post content")

    assert editor.title_editor.isHidden() is False
    assert editor.publish_button.isEnabled() is False

    editor.title_editor.setText("My WordPress Title")

    assert editor.publish_button.isEnabled() is True
    assert editor.post().title == "My WordPress Title"


def test_facebook_post_does_not_require_title(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Facebook content")

    assert editor.title_editor.isHidden() is True
    assert editor.publish_button.isEnabled() is True


def test_new_post_clears_wordpress_title(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.title_editor.setText("Previous title")
    editor.text_editor.setPlainText("Previous content")

    editor.new_post()

    assert editor.title_editor.text() == ""
    assert editor.post().title == ""


def test_post_editor_has_category_selector(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(
        editor.category_selector,
        RemoteCategorySelector,
    )


def test_post_editor_category_controls_start_disabled(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert not editor.category_selector.isEnabled()
    assert not editor.add_category_button.isEnabled()


def test_post_editor_categories_start_hidden(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert editor.categories_section.isHidden()


def test_post_editor_categories_are_inside_composer(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert editor.categories_section.parentWidget() is (
        editor.composer_panel
    )


def test_post_editor_categories_do_not_affect_post_model(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("Test content")

    post = editor.post()

    assert post.text == "Test content"
    assert post.tags == ()


def test_post_editor_category_selector_starts_empty(qtbot):
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert editor.category_selector.selected_ids() == ()
    assert editor.category_selector.available_categories() == ()


def test_post_editor_includes_selected_category_ids(qtbot) -> None:
    from socialflow.modules.posts.models.remote_category import RemoteCategory

    editor = PostEditor()
    qtbot.addWidget(editor)

    wordpress_account = Account(
        name="Category Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    editor.set_accounts((wordpress_account,))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.category_selector.set_available_categories(
        (
            RemoteCategory(10, "Technology"),
            RemoteCategory(20, "Python", parent_id=10),
        )
    )
    editor.category_selector.set_selected_ids((10, 20))

    assert editor.post().category_ids == (10, 20)


def test_post_editor_new_post_clears_categories(qtbot) -> None:
    from socialflow.modules.posts.models.remote_category import RemoteCategory

    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.category_selector.set_available_categories(
        (RemoteCategory(10, "Technology"),)
    )
    editor.category_selector.set_selected_ids((10,))

    editor.new_post()

    assert editor.category_selector.selected_ids() == ()
    assert editor.post().category_ids == ()


def test_post_editor_load_post_restores_categories(qtbot) -> None:
    from socialflow.modules.posts.models.remote_category import RemoteCategory

    editor = PostEditor()
    qtbot.addWidget(editor)

    wordpress_account = Account(
        name="Category Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    editor.set_accounts((wordpress_account,))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.category_selector.set_available_categories(
        (
            RemoteCategory(10, "Technology"),
            RemoteCategory(20, "Python", parent_id=10),
        )
    )

    post = Post(
        text="Existing draft",
        language=Language.ENGLISH,
        category_ids=(20,),
    )

    editor.load_post(post)

    assert editor.category_selector.selected_ids() == (20,)
    assert editor.post().category_ids == (20,)


def test_post_editor_publish_request_contains_categories(qtbot) -> None:
    from socialflow.modules.posts.models.remote_category import RemoteCategory

    editor = PostEditor()
    qtbot.addWidget(editor)

    wordpress_account = Account(
        name="Category Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    editor.set_accounts((wordpress_account,))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.category_selector.set_available_categories(
        (RemoteCategory(10, "Technology"),)
    )
    editor.category_selector.set_selected_ids((10,))
    editor.text_editor.setPlainText("Publishing with categories")

    request = editor.publish_request()

    assert request.post.category_ids == (10,)


def test_post_editor_does_not_publish_categories_to_two_wordpress_accounts(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    accounts = (
        Account(
            name="WordPress A",
            destination=PublishingDestination.WORDPRESS,
        ),
        Account(
            name="WordPress B",
            destination=PublishingDestination.WORDPRESS,
        ),
    )
    editor.set_accounts(accounts)
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.category_selector.set_selected_ids((10,))

    editor.destination_selector._checkboxes[1].setChecked(True)

    assert not editor.category_selector.isEnabled()
    assert not editor.add_category_button.isEnabled()
    assert editor.post().category_ids == ()
    assert editor.publish_request().post.category_ids == ()


def test_post_editor_allows_categories_for_one_wordpress_account(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    accounts = (
        Account(
            name="WordPress A",
            destination=PublishingDestination.WORDPRESS,
        ),
        Account(
            name="WordPress B",
            destination=PublishingDestination.WORDPRESS,
        ),
    )
    editor.set_accounts(accounts)
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.category_selector.set_selected_ids((10, 20))

    assert editor.post().category_ids == (10, 20)

    editor.destination_selector._checkboxes[1].setChecked(True)

    assert editor.post().category_ids == ()

    editor.destination_selector._checkboxes[1].setChecked(False)

    assert editor.post().category_ids == (10, 20)


def test_mixed_facebook_wordpress_requires_title(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    facebook = create_facebook_account()
    wordpress = Account(
        name="WordPress Test",
        destination=PublishingDestination.WORDPRESS,
    )

    editor.set_accounts((facebook, wordpress))
    editor.text_editor.setPlainText("Shared post content")

    editor.destination_selector._checkboxes[0].setChecked(True)
    assert editor.publish_button.isEnabled()
    assert editor.title_editor.isHidden()

    editor.destination_selector._checkboxes[1].setChecked(True)
    assert not editor.publish_button.isEnabled()
    assert not editor.title_editor.isHidden()

    editor.title_editor.setText("Shared post title")
    assert editor.publish_button.isEnabled()

    with qtbot.waitSignal(editor.publish_requested) as blocker:
        editor.publish_button.click()

    request = blocker.args[0]
    assert request.accounts == (facebook, wordpress)
    assert request.post.text == "Shared post content"
    assert request.post.title == "Shared post title"

    editor.destination_selector._checkboxes[1].setChecked(False)
    editor.title_editor.clear()

    assert editor.title_editor.isHidden()
    assert editor.publish_button.isEnabled()

def test_wordpress_selection_does_not_expand_editor_height(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((
        Account(
            name="WordPress Test",
            destination=PublishingDestination.WORDPRESS,
        ),
    ))

    editor.resize(1100, 420)
    editor.show()

    scroll_bar = editor.composer_scroll.verticalScrollBar()

    qtbot.waitUntil(lambda: scroll_bar.maximum() > 0)

    initial_height = editor.height()
    initial_scroll_maximum = scroll_bar.maximum()

    editor.destination_selector._checkboxes[0].setChecked(True)

    qtbot.waitUntil(
        lambda: scroll_bar.maximum() > initial_scroll_maximum
    )

    assert editor.height() == initial_height
    assert editor.categories_section.isVisible()
    assert editor.composer_scroll.widget() is editor.composer_panel