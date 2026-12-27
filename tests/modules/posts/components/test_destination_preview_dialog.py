import pytest

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import QDialogButtonBox

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.destination_content_preview import (
    DestinationContentPreview,
)
from socialflow.modules.posts.components.destination_preview_dialog import (
    DestinationPreviewDialog,
    DestinationPreviewPanel,
    OfflinePreviewBrowser,
)


def test_dialog_contains_destination_tabs(
    qtbot,
) -> None:
    previews = (
        DestinationContentPreview(
            destination=PublishingDestination.WORDPRESS,
            content="WordPress content",
        ),
        DestinationContentPreview(
            destination=PublishingDestination.FACEBOOK,
            content="Facebook content",
        ),
        DestinationContentPreview(
            destination=PublishingDestination.INSTAGRAM,
            content="Instagram content",
        ),
    )

    dialog = DestinationPreviewDialog(previews)
    qtbot.addWidget(dialog)

    assert dialog.tabs.count() == 3

    assert dialog.tabs.tabText(0) == "WordPress"
    assert dialog.tabs.tabText(1) == "Facebook"
    assert dialog.tabs.tabText(2) == "Instagram"


def test_wordpress_preview_displays_formatted_content(
    qtbot,
) -> None:
    preview = DestinationContentPreview(
        destination=PublishingDestination.WORDPRESS,
        content=(
            "<p><strong>Important</strong> news</p>"
        ),
        title="SocialFlow article",
        is_html=True,
    )

    panel = DestinationPreviewPanel(preview)
    qtbot.addWidget(panel)

    assert panel.title_label.text() == (
        "SocialFlow article"
    )

    assert panel.content_browser.toPlainText() == (
        "Important news"
    )

    cursor = QTextCursor(
        panel.content_browser.document()
    )

    cursor.setPosition(1)

    assert cursor.charFormat().fontWeight() == (
        QFont.Weight.Bold.value
    )

    assert "WordPress theme" in (
        panel.format_note.text()
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_plain_content_is_not_interpreted_as_html(
    qtbot,
    destination: PublishingDestination,
) -> None:
    content = "<strong>Literal text</strong>"

    panel = DestinationPreviewPanel(
        DestinationContentPreview(
            destination=destination,
            content=content,
        )
    )

    qtbot.addWidget(panel)

    assert panel.content_browser.toPlainText() == (
        content
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_social_preview_explains_plain_text_conversion(
    qtbot,
    destination: PublishingDestination,
) -> None:
    panel = DestinationPreviewPanel(
        DestinationContentPreview(
            destination=destination,
            content="• First\n• Second",
            converted_to_plain_text=True,
        )
    )

    qtbot.addWidget(panel)

    assert panel.title_label.isHidden()

    assert panel.content_browser.toPlainText() == (
        "• First\n• Second"
    )

    assert "converted to plain text" in (
        panel.format_note.text()
    )


def test_instagram_preview_displays_caption_count(
    qtbot,
) -> None:
    panel = DestinationPreviewPanel(
        DestinationContentPreview(
            destination=PublishingDestination.INSTAGRAM,
            content="A" * 100,
            caption_limit=2200,
        )
    )

    qtbot.addWidget(panel)

    assert panel.caption_count_label.text() == (
        "100 / 2200 characters"
    )

    assert panel.caption_error_label.isHidden()


def test_instagram_preview_displays_caption_error(
    qtbot,
) -> None:
    error = "Instagram caption exceeds the maximum."

    panel = DestinationPreviewPanel(
        DestinationContentPreview(
            destination=PublishingDestination.INSTAGRAM,
            content="A" * 2201,
            caption_limit=2200,
            caption_error=error,
        )
    )

    qtbot.addWidget(panel)

    assert panel.caption_count_label.text() == (
        "2201 / 2200 characters"
    )

    assert panel.caption_error_label.text() == error

    assert not panel.caption_error_label.isHidden()


def test_preview_browser_is_read_only(
    qtbot,
) -> None:
    browser = OfflinePreviewBrowser()
    qtbot.addWidget(browser)

    assert browser.isReadOnly()
    assert not browser.openLinks()
    assert not browser.openExternalLinks()


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/image.png",
        "file:///tmp/image.png",
    ],
)
def test_preview_browser_blocks_external_resources(
    qtbot,
    url: str,
) -> None:
    browser = OfflinePreviewBrowser()
    qtbot.addWidget(browser)

    assert browser.loadResource(
        2,
        QUrl(url),
    ) is None


def test_preview_dialog_close_button(
    qtbot,
) -> None:
    dialog = DestinationPreviewDialog(
        (
            DestinationContentPreview(
                destination=PublishingDestination.WORDPRESS,
                content="Preview content",
            ),
        )
    )

    qtbot.addWidget(dialog)

    close_button = dialog.buttons.button(
        QDialogButtonBox.StandardButton.Close
    )

    assert close_button is not None

    with qtbot.waitSignal(
        dialog.rejected,
        timeout=1000,
    ):
        close_button.click()