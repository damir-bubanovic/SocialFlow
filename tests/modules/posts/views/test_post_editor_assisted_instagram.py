"""PostEditor assisted instagram tests."""

from pathlib import Path
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.post_editor import PostEditor

from tests.modules.posts.views.post_editor_helpers import (
    create_facebook_account,
)


def test_facebook_assisted_instagram_requires_facebook_account(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    editor.set_accounts((instagram,))
    editor.text_editor.setPlainText("Instagram content")

    image_path = tmp_path / "image.jpg"
    image_path.touch()

    editor.image_selector.set_selected_images(
        (ImageAttachment(path=image_path),)
    )

    editor.destination_selector._checkboxes[0].setChecked(True)

    assert not editor.publish_button.isEnabled()

    with qtbot.assertNotEmitted(editor.publish_requested):
        editor._request_publish()


def test_facebook_assisted_instagram_rejects_multiple_facebook_accounts(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Second Facebook",
            destination=PublishingDestination.FACEBOOK,
        ),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    image_path = tmp_path / "image.jpg"
    image_path.touch()

    editor.image_selector.set_selected_images(
        (ImageAttachment(path=image_path),)
    )

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    assert not editor.publish_button.isEnabled()

    with qtbot.assertNotEmitted(editor.publish_requested):
        editor._request_publish()


def test_facebook_assisted_instagram_accepts_one_facebook_account(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    image_path = tmp_path / "image.jpg"
    image_path.touch()

    editor.image_selector.set_selected_images(
        (ImageAttachment(path=image_path),)
    )

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    assert editor.publish_button.isEnabled()

    with qtbot.waitSignal(editor.publish_requested) as blocker:
        editor.publish_button.click()

    assert blocker.args[0].accounts == accounts


def test_facebook_assisted_instagram_requires_an_image(
    qtbot,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    assert not editor.publish_button.isEnabled()

    with qtbot.assertNotEmitted(editor.publish_requested):
        editor._request_publish()


def test_facebook_assisted_instagram_rejects_multiple_images(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.jpg"

    first_path.touch()
    second_path.touch()

    editor.image_selector.set_selected_images(
        (
            ImageAttachment(path=first_path),
            ImageAttachment(path=second_path),
        )
    )

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    assert not editor.publish_button.isEnabled()

    with qtbot.assertNotEmitted(editor.publish_requested):
        editor._request_publish()


def test_facebook_assisted_instagram_revalidates_image_selection(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.jpg"

    first_path.touch()
    second_path.touch()

    first_image = ImageAttachment(path=first_path)
    second_image = ImageAttachment(path=second_path)

    assert not editor.publish_button.isEnabled()

    editor.image_selector.set_selected_images((first_image,))

    assert editor.publish_button.isEnabled()

    editor.image_selector.set_selected_images(
        (first_image, second_image)
    )

    assert not editor.publish_button.isEnabled()

    editor.image_selector.remove_image(second_image)

    assert editor.publish_button.isEnabled()

    editor.image_selector.clear_button.click()

    assert not editor.publish_button.isEnabled()


def test_facebook_assisted_instagram_displays_dependency_message(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Second Facebook",
            destination=PublishingDestination.FACEBOOK,
        ),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    image_path = tmp_path / "image.jpg"
    image_path.touch()

    editor.image_selector.set_selected_images(
        (ImageAttachment(path=image_path),)
    )

    first_facebook, second_facebook, instagram = (
        editor.destination_selector._checkboxes
    )

    instagram.setChecked(True)

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one Facebook Page."
    )
    assert not editor.publishing_validation_label.isHidden()

    first_facebook.setChecked(True)

    assert editor.publishing_validation_label.text() == ""
    assert editor.publishing_validation_label.isHidden()

    second_facebook.setChecked(True)

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one Facebook Page."
    )
    assert not editor.publishing_validation_label.isHidden()

    instagram.setChecked(False)

    assert editor.publishing_validation_label.text() == ""
    assert editor.publishing_validation_label.isHidden()


def test_facebook_assisted_instagram_displays_image_message(
    qtbot,
    tmp_path: Path,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_facebook_assisted_instagram_enabled(True)

    accounts = (
        create_facebook_account(),
        Account(
            name="Main Instagram",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    editor.set_accounts(accounts)
    editor.text_editor.setPlainText("Shared content")

    for checkbox in editor.destination_selector._checkboxes:
        checkbox.setChecked(True)

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one image."
    )
    assert not editor.publishing_validation_label.isHidden()

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.jpg"

    first_path.touch()
    second_path.touch()

    first_image = ImageAttachment(path=first_path)
    second_image = ImageAttachment(path=second_path)

    editor.image_selector.set_selected_images((first_image,))

    assert editor.publishing_validation_label.text() == ""
    assert editor.publishing_validation_label.isHidden()

    editor.image_selector.set_selected_images(
        (first_image, second_image)
    )

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one image."
    )
    assert not editor.publishing_validation_label.isHidden()

    editor.image_selector.remove_image(second_image)

    assert editor.publishing_validation_label.text() == ""
    assert editor.publishing_validation_label.isHidden()

    editor.image_selector.clear_button.click()

    assert editor.publishing_validation_label.text() == (
        "Instagram publishing requires exactly one image."
    )
    assert not editor.publishing_validation_label.isHidden()
