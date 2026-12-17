from PySide6.QtCore import QSize

from socialflow.modules.posts.components.publish_button import PublishButton
from socialflow.ui.icons import get_icon


def test_publish_button_is_disabled_by_default(qtbot) -> None:
    button = PublishButton()
    qtbot.addWidget(button)

    assert not button.isEnabled()


def test_publish_button_can_be_enabled(qtbot) -> None:
    button = PublishButton()
    qtbot.addWidget(button)

    button.set_post_available(True)

    assert button.isEnabled()


def test_publish_button_can_be_disabled(qtbot) -> None:
    button = PublishButton()
    qtbot.addWidget(button)

    button.set_post_available(True)
    button.set_post_available(False)

    assert not button.isEnabled()

def test_publish_button_icon(qtbot) -> None:
    button = PublishButton()
    qtbot.addWidget(button)

    size = QSize(18, 18)

    assert button.text() == "Publish"
    assert button.iconSize() == size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon("publish").pixmap(size).toImage()
    )