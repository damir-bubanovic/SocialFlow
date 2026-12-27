"""PostEditor basic tests."""

from PySide6.QtCore import QSize
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import QTextEdit, QWidget

from socialflow.ui.icons import get_icon
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.components.destination_selector import DestinationSelector
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.components.publish_button import PublishButton

from tests.modules.posts.views.post_editor_helpers import (
    create_facebook_account,
)
from socialflow.modules.posts.components.rich_text_toolbar import (
    RichTextToolbar,
)


def test_post_editor_is_widget(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(editor, QWidget)


def test_post_editor_contains_text_editor(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(editor.text_editor, QTextEdit)


def test_post_editor_has_placeholder(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert editor.text_editor.placeholderText() == "Write your post..."


def test_post_editor_returns_post_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("Hello from SocialFlow")

    assert editor.post_text() == "Hello from SocialFlow"


def test_post_editor_returns_post(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.language_controls.selector.setCurrentIndex(1)

    post = editor.post()

    assert isinstance(post, Post)
    assert post.text == "Hello from SocialFlow"
    assert post.language == Language.ENGLISH


def test_post_editor_contains_publish_button(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(editor.publish_button, PublishButton)


def test_publish_button_is_disabled_without_account(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("Hello from SocialFlow")

    assert not editor.publish_button.isEnabled()


def test_publish_button_is_enabled_with_content_and_account(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.destination_selector._checkboxes[0].setChecked(True)

    assert editor.publish_button.isEnabled()


def test_publish_button_is_disabled_when_post_has_no_content(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.text_editor.setPlainText("Hello")
    editor.text_editor.setPlainText("   ")

    assert not editor.publish_button.isEnabled()


def test_post_editor_emits_publish_request(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    account = create_facebook_account()
    editor.set_accounts((account,))
    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.destination_selector._checkboxes[0].setChecked(True)

    with qtbot.waitSignal(editor.publish_requested) as blocker:
        editor.publish_button.click()

    request = blocker.args[0]

    assert isinstance(request, PublishRequest)
    assert request.post.text == "Hello from SocialFlow"
    assert request.post.language == Language.ENGLISH
    assert request.accounts == (account,)


def test_post_editor_contains_destination_selector(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(editor.destination_selector, DestinationSelector)


def test_post_editor_returns_selected_accounts(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    facebook = create_facebook_account()
    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    editor.set_accounts((facebook, instagram))

    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.destination_selector._checkboxes[1].setChecked(True)

    assert editor.selected_accounts() == (
        facebook,
        instagram,
    )


def test_publish_button_is_disabled_when_account_is_removed(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.text_editor.setPlainText("Hello from SocialFlow")

    checkbox = editor.destination_selector._checkboxes[0]

    checkbox.setChecked(True)
    checkbox.setChecked(False)

    assert not editor.publish_button.isEnabled()


def test_post_editor_returns_publish_request(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    editor.set_accounts((account,))
    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.destination_selector._checkboxes[0].setChecked(True)

    request = editor.publish_request()

    assert request.post.text == "Hello from SocialFlow"
    assert request.accounts == (account,)


def test_publish_button_remains_disabled_during_publishing(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Initial content")

    assert editor.publish_button.isEnabled()

    editor.set_publishing_busy(True)

    assert not editor.publish_button.isEnabled()

    editor.text_editor.setPlainText("Updated content")

    assert not editor.publish_button.isEnabled()

    editor.set_publishing_busy(False)

    assert editor.publish_button.isEnabled()


def test_publish_button_revalidates_draft_after_publishing(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Initial content")

    assert editor.publish_button.isEnabled()

    editor.set_publishing_busy(True)
    editor.text_editor.clear()
    editor.set_publishing_busy(False)

    assert not editor.publish_button.isEnabled()


def test_publish_request_is_blocked_during_publishing(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)
    editor.text_editor.setPlainText("Initial content")

    requests: list[PublishRequest] = []
    editor.publish_requested.connect(requests.append)

    editor.set_publishing_busy(True)
    editor._request_publish()

    assert requests == []

    editor.set_publishing_busy(False)
    editor._request_publish()

    assert len(requests) == 1

def test_post_editor_add_category_button_icon(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    button = editor.add_category_button
    size = QSize(18, 18)

    assert button.text() == "Add category..."
    assert button.iconSize() == size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon("folder-plus").pixmap(size).toImage()
    )

def test_post_editor_preserves_plain_text_mode(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "First paragraph.\n\nSecond paragraph."
    )

    assert not editor.text_editor.acceptRichText()

    assert editor.post().text == (
        "First paragraph.\n\nSecond paragraph."
    )
    assert editor.post().rich_text is None

def test_post_editor_contains_rich_text_toolbar(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert isinstance(
        editor.rich_text_toolbar,
        RichTextToolbar,
    )

    layout = editor.composer_panel.layout()

    assert layout is not None

    assert (
        layout.indexOf(editor.rich_text_toolbar)
        == layout.indexOf(editor.text_editor) - 1
    )


def test_toolbar_formatting_is_included_in_publish_request(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.text_editor.setPlainText(
        "Formatted SocialFlow post"
    )

    cursor = editor.text_editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    editor.text_editor.setTextCursor(cursor)

    editor.rich_text_toolbar.bold_action.trigger()

    assert (
        cursor.charFormat().fontWeight()
        == QFont.Weight.Bold.value
    )

    request = editor.publish_request()

    assert request.post.text == "Formatted SocialFlow post"
    assert request.post.rich_text is not None
    assert request.post.rich_text.plain_text == request.post.text
    assert editor.publish_button.isEnabled()


def test_toolbar_clear_formatting_restores_plain_post(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("SocialFlow post")

    cursor = editor.text_editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    editor.text_editor.setTextCursor(cursor)

    editor.rich_text_toolbar.bold_action.trigger()

    assert editor.post().rich_text is not None

    editor.rich_text_toolbar.clear_formatting_action.trigger()

    assert editor.post().text == "SocialFlow post"
    assert editor.post().rich_text is None

def test_preview_is_disabled_for_empty_draft(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert not editor.preview_button.isEnabled()


def test_preview_is_available_without_selected_accounts(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "SocialFlow preview"
    )

    assert editor.selected_accounts() == ()
    assert editor.preview_button.isEnabled()
    assert not editor.publish_button.isEnabled()


def test_preview_emits_current_post(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "Preview content"
    )

    with qtbot.waitSignal(
        editor.preview_requested,
        timeout=1000,
    ) as blocker:
        editor.preview_button.click()

    assert blocker.args == [editor.post()]


def test_preview_is_disabled_during_publishing(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "Preview content"
    )

    assert editor.preview_button.isEnabled()

    editor.set_publishing_busy(True)

    assert not editor.preview_button.isEnabled()

    editor.set_publishing_busy(False)

    assert editor.preview_button.isEnabled()


def test_new_post_disables_preview(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "Existing draft"
    )

    assert editor.preview_button.isEnabled()

    editor.new_post()

    assert not editor.preview_button.isEnabled()