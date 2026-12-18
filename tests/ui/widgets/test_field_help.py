"""Tests for reusable field help controls."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
)

from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import (
    FieldHelp,
    FieldHelpButton,
    FieldHelpLabel,
)


def test_field_help_button_has_icon_tooltip_and_accessible_name(qtbot):
    button = FieldHelpButton(
        "Example",
        FieldHelp("Short tip", "Detailed instructions"),
    )
    qtbot.addWidget(button)

    assert button.toolTip() == (
        "<qt>Short tip<br><small><i>Click for details.</i></small></qt>"
    )
    assert button.accessibleName() == "Help: Example"
    assert button.accessibleDescription() == "Short tip"
    assert button.focusPolicy() == Qt.FocusPolicy.StrongFocus
    assert button.text() == ""

    size = QSize(16, 16)

    assert button.iconSize() == size
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon("info").pixmap(size).toImage()
    )


@pytest.mark.parametrize("keyboard", [False, True])
def test_field_help_dialog_opens_and_closes(qtbot, keyboard):
    button = FieldHelpButton(
        "Example",
        FieldHelp("Short tip", "Detailed instructions"),
    )
    qtbot.addWidget(button)

    button.show()
    button.setFocus()

    if keyboard:
        qtbot.keyClick(button, Qt.Key.Key_Space)
    else:
        qtbot.mouseClick(button, Qt.MouseButton.LeftButton)

    dialog = button.findChild(QDialog)

    assert dialog is not None
    assert dialog.isVisible()
    assert dialog.windowTitle() == "Help: Example"
    assert dialog.findChild(QLabel).text() == "Detailed instructions"
    assert dialog.findChild(QLabel).textFormat() == (
        Qt.TextFormat.PlainText
    )
    assert dialog.isModal()

    close_button = dialog.findChild(QDialogButtonBox).button(
        QDialogButtonBox.StandardButton.Close
    )

    with qtbot.waitSignal(dialog.finished):
        qtbot.mouseClick(
            close_button,
            Qt.MouseButton.LeftButton,
        )


@pytest.mark.parametrize(
    ("url", "has_documentation"),
    [
        ("https://example.com/help", True),
        ("http://example.com/help", False),
        ("file:///tmp/help", False),
        (None, False),
    ],
)
def test_field_help_documentation_opens_only_on_request(
    qtbot,
    url,
    has_documentation,
):
    button = FieldHelpButton(
        "Example",
        FieldHelp("Short tip", "Details", url),
    )
    qtbot.addWidget(button)
    button.show()

    with patch(
        "socialflow.ui.widgets.field_help.QDesktopServices.openUrl"
    ) as open_url:
        button.click()

        dialog = button.findChild(QDialog)

        documentation = [
            child
            for child in dialog.findChildren(QPushButton)
            if child.text() == "Read documentation"
        ]

        open_url.assert_not_called()

        assert bool(documentation) is has_documentation

        if has_documentation:
            qtbot.mouseClick(
                documentation[0],
                Qt.MouseButton.LeftButton,
            )

            open_url.assert_called_once_with(QUrl(url))

        dialog.reject()


def test_field_help_label_keeps_help_and_label_together(qtbot):
    row = FieldHelpLabel(
        "Example",
        FieldHelp("Short tip", "Details"),
    )
    qtbot.addWidget(row)

    row.show()

    assert row.label.text() == "Example"
    assert row.help_button.isVisible()

    row.hide()

    assert not row.label.isVisible()
    assert not row.help_button.isVisible()