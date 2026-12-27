"""PostEditor draft tests."""

from pathlib import Path
from PySide6.QtGui import (
    QFont,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QFileDialog, QPushButton
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.models.tag import Tag

from tests.modules.posts.views.post_editor_helpers import (
    create_facebook_account,
)
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)


def test_post_contains_selected_images(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    image_path = tmp_path / "socialflow-image.jpg"
    image_path.touch()

    image = ImageAttachment(path=image_path)

    editor.image_selector._images = (image,)

    post = editor.post()

    assert post.images == (image,)


def test_post_editor_includes_selected_tags_in_publish_request(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    account = create_facebook_account()

    editor.set_accounts((account,))
    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.tag_selector.tag_input.setText("SocialFlow")
    editor.tag_selector.add_button.click()

    requests = []
    editor.publish_requested.connect(requests.append)

    editor.publish_button.click()

    assert len(requests) == 1
    assert requests[0].post.tags == (
        Tag(name="SocialFlow"),
    )
    assert requests[0].accounts == (account,)


def test_tag_creation_is_disabled_without_selected_account(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    assert not editor.tag_selector.tag_input.isEnabled()
    assert not editor.tag_selector.add_button.isEnabled()


def test_tag_creation_is_enabled_when_account_is_selected(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))
    editor.destination_selector._checkboxes[0].setChecked(True)

    assert editor.tag_selector.tag_input.isEnabled()
    assert editor.tag_selector.add_button.isEnabled()


def test_tag_creation_is_disabled_when_account_is_deselected(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_accounts((create_facebook_account(),))

    checkbox = editor.destination_selector._checkboxes[0]

    checkbox.setChecked(True)

    assert editor.tag_selector.tag_input.isEnabled()
    assert editor.tag_selector.add_button.isEnabled()

    checkbox.setChecked(False)

    assert not editor.tag_selector.tag_input.isEnabled()
    assert not editor.tag_selector.add_button.isEnabled()


def test_post_editor_loads_post_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    post = Post(
        text="Historical publication",
        language=Language.ENGLISH,
    )

    editor.load_post(post)

    assert editor.post_text() == "Historical publication"


def test_post_editor_loads_post_tags(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    post = Post(
        text="Historical publication",
        language=Language.ENGLISH,
        tags=(
            Tag(name="SocialFlow"),
            Tag(name="Python"),
        ),
    )

    editor.load_post(post)

    assert editor.tag_selector.selected_tags() == (
        Tag(name="SocialFlow"),
        Tag(name="Python"),
    )


def test_post_editor_loads_post_images(
    qtbot,
    tmp_path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    image_path = tmp_path / "historical.jpg"
    image_path.touch()

    image = ImageAttachment(path=image_path)

    post = Post(
        text="Historical publication",
        language=Language.ENGLISH,
        images=(image,),
    )

    editor.load_post(post)

    assert editor.image_selector.selected_images() == (
        image,
    )


def test_new_post_clears_content_but_preserves_accounts(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    account = create_facebook_account()
    editor.set_accounts((account,))
    editor.destination_selector._checkboxes[0].setChecked(True)

    editor.text_editor.setPlainText("Hello from SocialFlow")
    editor.new_post()

    assert editor.post_text() == ""
    assert editor.image_selector.selected_images() == ()
    assert editor.tag_selector.selected_tags() == ()
    assert editor.selected_accounts() == (account,)
    assert not editor.publish_button.isEnabled()


def test_image_selector_is_disabled_during_publishing(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    image_path = tmp_path / "source.png"
    image_path.touch()

    attachment = ImageAttachment(path=image_path)

    selector = editor.image_selector
    selector.set_selected_images((attachment,))

    dialog_calls = []

    def open_file_dialog(*_args, **_kwargs):
        dialog_calls.append(True)
        return [], ""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        open_file_dialog,
    )

    preview_container = (
        selector.preview_layout.itemAt(0).widget()
    )

    assert preview_container is not None

    remove_button = preview_container.findChild(
        QPushButton
    )

    assert remove_button is not None

    assert selector.isEnabled()
    assert selector.select_button.isEnabled()
    assert selector.clear_button.isEnabled()
    assert remove_button.isEnabled()

    editor.set_publishing_busy(True)

    assert not selector.isEnabled()
    assert not selector.select_button.isEnabled()
    assert not selector.clear_button.isEnabled()
    assert not remove_button.isEnabled()

    selector.select_button.click()
    selector.clear_button.click()
    remove_button.click()

    assert dialog_calls == []
    assert selector.selected_images() == (attachment,)

    editor.set_publishing_busy(False)

    assert selector.isEnabled()
    assert selector.select_button.isEnabled()
    assert selector.clear_button.isEnabled()
    assert remove_button.isEnabled()

    selector.select_button.click()

    assert dialog_calls == [True]

    remove_button.click()

    assert selector.selected_images() == ()
    assert image_path.is_file()

def test_plain_post_has_no_rich_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "Hello from SocialFlow.\nOvo je hrvatski tekst."
    )

    editor._paragraph_highlighter.rehighlight()

    assert editor.post().rich_text is None


def test_publish_request_contains_rich_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        "Formatted SocialFlow post"
    )

    cursor = editor.text_editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)

    text_format = QTextCharFormat()
    text_format.setFontWeight(
        QFont.Weight.Bold.value
    )
    cursor.mergeCharFormat(text_format)

    request = editor.publish_request()

    assert request.post.rich_text is not None
    assert request.post.text == "Formatted SocialFlow post"
    assert request.post.rich_text.plain_text == request.post.text


def test_new_post_removes_rich_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText("Formatted post")

    cursor = editor.text_editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)

    text_format = QTextCharFormat()
    text_format.setFontItalic(True)
    cursor.mergeCharFormat(text_format)

    assert editor.post().rich_text is not None

    editor.new_post()

    assert editor.post().text == ""
    assert editor.post().rich_text is None

    editor.text_editor.insertPlainText("New post")

    assert editor.post().rich_text is None

def test_post_editor_restores_rich_text(qtbot) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    document = RichTextDocument(
        plain_text="Formatted historical post",
        html=(
            "<html><body>"
            "<p><strong>Formatted historical post</strong></p>"
            "</body></html>"
        ),
    )

    post = Post(
        text=document.plain_text,
        language=Language.ENGLISH,
        title="Historical title",
        rich_text=document,
    )

    editor.load_post(post)

    assert editor.post_text() == post.text
    assert editor.title_editor.text() == post.title

    cursor = editor.text_editor.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    cursor.movePosition(QTextCursor.MoveOperation.NextCharacter)

    assert cursor.charFormat().fontWeight() == QFont.Weight.Bold.value

    restored = editor.publish_request().post

    assert restored.text == post.text
    assert restored.rich_text is not None
    assert restored.rich_text.plain_text == post.text


def test_loading_plain_post_after_formatted_post(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    formatted = Post(
        text="Formatted post",
        language=Language.ENGLISH,
        rich_text=RichTextDocument(
            plain_text="Formatted post",
            html=(
                "<html><body>"
                "<p><strong>Formatted post</strong></p>"
                "</body></html>"
            ),
        ),
    )

    plain = Post(
        text="Plain post",
        language=Language.ENGLISH,
    )

    editor.load_post(formatted)

    assert editor.post().rich_text is not None

    editor.load_post(plain)

    assert editor.post_text() == plain.text
    assert editor.post().rich_text is None