"""Tests for the reusable sensitive-text copy button."""

from unittest.mock import Mock

import pytest

from PySide6.QtCore import QEvent
from shiboken6 import isValid

from PySide6.QtGui import QClipboard
from PySide6.QtWidgets import QLineEdit, QWidget

from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import (
    PasswordVisibilityButton,
    SensitiveTextCopyButton,
)


@pytest.fixture
def copy_controls(qtbot, monkeypatch):
    token_input = QLineEdit()
    token_input.setText("test-user-access-token")

    visibility_button = PasswordVisibilityButton(
        token_input,
        secret_name="access token",
    )

    copy_button = SensitiveTextCopyButton(
        visibility_button
    )

    for widget in (
        token_input,
        visibility_button,
        copy_button,
    ):
        qtbot.addWidget(widget)

    clipboard = Mock()

    application = Mock()
    application.clipboard.return_value = clipboard

    monkeypatch.setattr(
        "socialflow.ui.widgets.sensitive_text_copy_button."
        "QApplication",
        application,
    )

    return (
        token_input,
        visibility_button,
        copy_button,
        clipboard,
    )


def test_copy_starts_disabled_while_masked(
    copy_controls,
):
    _, _, copy_button, clipboard = copy_controls

    assert not copy_button.isEnabled()

    copy_button.click()
    copy_button.copy_secret()

    clipboard.setText.assert_not_called()


def test_revealed_token_can_be_copied(
    copy_controls,
):
    token_input, visibility_button, copy_button, clipboard = (
        copy_controls
    )

    visibility_button.click()

    assert copy_button.isEnabled()

    copy_button.click()

    clipboard.setText.assert_called_once_with(
        token_input.text(),
        QClipboard.Mode.Clipboard,
    )

    assert copy_button.toolTip() == (
        "Access token copied to clipboard"
    )

    expected = get_icon("status-success").pixmap(
        copy_button.iconSize()
    ).toImage()

    assert (
        copy_button.icon().pixmap(
            copy_button.iconSize()
        ).toImage()
        == expected
    )


def test_hiding_token_disables_copy(
    copy_controls,
):
    _, visibility_button, copy_button, clipboard = (
        copy_controls
    )

    visibility_button.click()
    assert copy_button.isEnabled()

    visibility_button.reset_visibility()

    assert not copy_button.isEnabled()

    copy_button.click()
    copy_button.copy_secret()

    clipboard.setText.assert_not_called()


@pytest.mark.parametrize(
    "text",
    ["", " ", "   "],
)
def test_blank_token_cannot_be_copied(
    copy_controls,
    text,
):
    token_input, visibility_button, copy_button, clipboard = (
        copy_controls
    )

    visibility_button.click()

    token_input.setText(text)

    assert not copy_button.isEnabled()

    copy_button.copy_secret()

    clipboard.setText.assert_not_called()


def test_copy_state_follows_text_changes(
    copy_controls,
):
    token_input, visibility_button, copy_button, _ = (
        copy_controls
    )

    visibility_button.click()

    token_input.clear()

    assert not copy_button.isEnabled()

    token_input.setText("replacement-token")

    assert copy_button.isEnabled()


def test_disabled_input_prevents_copying(
    copy_controls,
):
    token_input, visibility_button, copy_button, clipboard = (
        copy_controls
    )

    visibility_button.click()

    assert copy_button.isEnabled()

    token_input.setEnabled(False)

    assert not copy_button.isEnabled()

    copy_button.copy_secret()

    clipboard.setText.assert_not_called()

    token_input.setEnabled(True)

    assert copy_button.isEnabled()


def test_copy_feedback_resets_automatically(
    qtbot,
    monkeypatch,
    copy_controls,
):
    _, visibility_button, copy_button, _ = copy_controls

    monkeypatch.setattr(
        "socialflow.ui.widgets.sensitive_text_copy_button."
        "COPY_FEEDBACK_MS",
        25,
    )

    visibility_button.click()
    copy_button.click()

    assert copy_button.toolTip() == (
        "Access token copied to clipboard"
    )

    qtbot.waitUntil(
        lambda: copy_button.toolTip()
        == "Copy access token",
        timeout=1000,
    )

    expected = get_icon("copy").pixmap(
        copy_button.iconSize()
    ).toImage()

    assert (
        copy_button.icon().pixmap(
            copy_button.iconSize()
        ).toImage()
        == expected
    )


def test_copy_button_is_not_default_action(
    copy_controls,
):
    _, _, copy_button, _ = copy_controls

    assert not copy_button.autoDefault()
    assert not copy_button.isDefault()

    assert copy_button.accessibleName() == (
        "Copy access token"
    )

@pytest.mark.parametrize(
    "attribute",
    [
        "_secret_input",
        "_feedback_timer",
        "_secret_name",
    ],
)
def test_incomplete_widget_state_is_safe(
    monkeypatch,
    copy_controls,
    attribute,
):
    token_input, visibility_button, copy_button, clipboard = (
        copy_controls
    )

    visibility_button.click()

    with monkeypatch.context() as context:
        context.delattr(copy_button, attribute)

        assert copy_button.eventFilter(
            token_input,
            QEvent(QEvent.Type.User),
        ) is False

        assert copy_button.eventFilter(
            token_input,
            QEvent(QEvent.Type.EnabledChange),
        ) is False

        copy_button._sync_enabled_state()
        copy_button.copy_secret()

    clipboard.setText.assert_not_called()


def test_copy_controls_can_be_destroyed_with_parent(
    qtbot,
):
    parent = QWidget()

    token_input = QLineEdit(parent)
    token_input.setText("test-token")

    visibility_button = PasswordVisibilityButton(
        token_input,
        parent,
    )

    copy_button = SensitiveTextCopyButton(
        visibility_button,
        parent,
    )

    visibility_button.click()

    assert copy_button.isEnabled()

    with qtbot.waitSignal(
        parent.destroyed,
        timeout=1000,
    ):
        parent.deleteLater()

    assert not isValid(copy_button)