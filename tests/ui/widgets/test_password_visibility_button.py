"""Tests for the reusable password visibility button."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit

from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import PasswordVisibilityButton


@pytest.fixture
def visibility_controls(qtbot):
    password_input = QLineEdit()
    password_input.setText("test-secret")

    button = PasswordVisibilityButton(password_input)

    qtbot.addWidget(password_input)
    qtbot.addWidget(button)

    return password_input, button


def test_password_is_hidden_by_default(visibility_controls):
    password_input, button = visibility_controls

    assert password_input.echoMode() == QLineEdit.EchoMode.Password
    assert button.toolTip() == "Show password"
    assert button.accessibleName() == "Show password"
    assert button.text() == ""
    assert not button.icon().isNull()


def test_click_reveals_password(qtbot, visibility_controls):
    password_input, button = visibility_controls

    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)

    assert password_input.echoMode() == QLineEdit.EchoMode.Normal
    assert button.toolTip() == "Hide password"
    assert button.accessibleName() == "Hide password"


def test_second_click_hides_password(visibility_controls):
    password_input, button = visibility_controls

    button.click()
    button.click()

    assert password_input.echoMode() == QLineEdit.EchoMode.Password
    assert button.toolTip() == "Show password"


def test_reset_restores_masked_state(visibility_controls):
    password_input, button = visibility_controls

    button.click()
    button.reset_visibility()

    assert password_input.echoMode() == QLineEdit.EchoMode.Password
    assert button.toolTip() == "Show password"
    assert button.accessibleName() == "Show password"


@pytest.mark.parametrize("visible", [True, False])
def test_explicit_visibility(visibility_controls, visible):
    password_input, button = visibility_controls

    button.set_password_visible(visible)

    expected_mode = (
        QLineEdit.EchoMode.Normal
        if visible
        else QLineEdit.EchoMode.Password
    )

    assert password_input.echoMode() == expected_mode


def test_visibility_changes_preserve_text(visibility_controls):
    password_input, button = visibility_controls

    button.click()
    button.click()
    button.reset_visibility()

    assert password_input.text() == "test-secret"


@pytest.mark.parametrize(
    ("visible", "icon_name"),
    [(False, "eye-off"), (True, "eye")],
)
def test_visibility_uses_correct_icon(
    visibility_controls,
    visible,
    icon_name,
):
    _, button = visibility_controls

    button.set_password_visible(visible)

    actual = button.icon().pixmap(button.iconSize()).toImage()
    expected = get_icon(icon_name).pixmap(
        button.iconSize()
    ).toImage()

    assert not actual.isNull()
    assert actual == expected


def test_multiple_buttons_are_independent(qtbot):
    first_input = QLineEdit()
    second_input = QLineEdit()

    first_button = PasswordVisibilityButton(first_input)
    second_button = PasswordVisibilityButton(second_input)

    for widget in (
        first_input,
        second_input,
        first_button,
        second_button,
    ):
        qtbot.addWidget(widget)

    first_button.click()

    assert first_input.echoMode() == QLineEdit.EchoMode.Normal
    assert second_input.echoMode() == QLineEdit.EchoMode.Password
    assert second_button.toolTip() == "Show password"


def test_button_is_not_default_action(visibility_controls):
    _, button = visibility_controls

    assert not button.autoDefault()
    assert not button.isDefault()

def test_access_token_visibility_uses_token_specific_labels(qtbot):
    token_input = QLineEdit()
    token_input.setText("test-token")

    button = PasswordVisibilityButton(
        token_input,
        secret_name="access token",
    )

    qtbot.addWidget(token_input)
    qtbot.addWidget(button)

    assert button.toolTip() == "Show access token"
    assert button.accessibleName() == "Show access token"

    button.click()

    assert token_input.echoMode() == QLineEdit.EchoMode.Normal
    assert button.toolTip() == "Hide access token"
    assert button.accessibleName() == "Hide access token"

    button.reset_visibility()

    assert token_input.echoMode() == QLineEdit.EchoMode.Password
    assert token_input.text() == "test-token"
    assert button.toolTip() == "Show access token"