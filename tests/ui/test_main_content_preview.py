import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.posts.components.destination_preview_dialog import (
    DestinationPreviewDialog,
    DestinationPreviewPanel,
)
from socialflow.ui.main_content import MainContent

from tests.ui.main_content_fixtures import (
    isolate_socialflow_data,
)


pytestmark = pytest.mark.usefixtures(
    isolate_socialflow_data.__name__
)


def test_main_content_opens_all_destination_previews(
    qtbot,
    monkeypatch,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.posts_page
    editor = page.post_editor

    editor.text_editor.setPlainText(
        "SocialFlow preview content"
    )

    original_post = editor.post()
    opened_tabs = []

    def inspect_dialog(
        dialog: DestinationPreviewDialog,
    ) -> int:
        for index in range(
            dialog.tabs.count()
        ):
            panel = dialog.tabs.widget(index)

            assert isinstance(
                panel,
                DestinationPreviewPanel,
            )

            opened_tabs.append(
                (
                    dialog.tabs.tabText(index),
                    panel.content_browser.toPlainText(),
                )
            )

        return 0

    monkeypatch.setattr(
        DestinationPreviewDialog,
        "exec",
        inspect_dialog,
    )

    assert not editor.preview_button.isHidden()
    assert editor.selected_accounts() == ()

    editor.preview_button.click()

    assert opened_tabs == [
        (
            "WordPress",
            "SocialFlow preview content",
        ),
        (
            "Facebook",
            "SocialFlow preview content",
        ),
        (
            "Instagram",
            "SocialFlow preview content",
        ),
    ]

    assert editor.post() == original_post
    assert not page.publishing_is_running


def test_preview_failure_preserves_draft(
    qtbot,
    monkeypatch,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.posts_page
    editor = page.post_editor

    editor.text_editor.setPlainText(
        "Current draft"
    )

    original_post = editor.post()

    def fail_preview(
        _post,
        _destination,
    ):
        raise ValueError(
            "Simulated preview failure."
        )

    monkeypatch.setattr(
        page,
        "_destination_preview_builder",
        fail_preview,
    )

    with qtbot.waitSignal(
        page.notification_requested,
        timeout=1000,
    ) as blocker:
        editor.preview_button.click()

    notification = blocker.args[0]

    assert notification.severity is (
        NotificationSeverity.ERROR
    )

    assert notification.title == (
        "Preview unavailable"
    )

    assert editor.post() == original_post
    assert not page.publishing_is_running