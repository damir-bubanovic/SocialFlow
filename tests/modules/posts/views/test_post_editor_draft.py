"""PostEditor draft tests."""

from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QPushButton
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.posts.models.tag import Tag

from tests.modules.posts.views.post_editor_helpers import (
    create_facebook_account,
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
