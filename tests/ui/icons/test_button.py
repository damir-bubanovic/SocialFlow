"""Tests for reusable button icon configuration."""

import pytest
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QPushButton

from socialflow.ui.icons import set_button_icon


def test_set_button_icon(qtbot):
    button = QPushButton("Save changes")
    qtbot.addWidget(button)

    set_button_icon(button, "save")

    assert not button.icon().isNull()
    assert button.iconSize() == QSize(18, 18)
    assert button.text() == "Save changes"


@pytest.mark.parametrize("size", [16, 20, 24, 32])
def test_set_button_icon_custom_size(qtbot, size):
    button = QPushButton()
    qtbot.addWidget(button)

    set_button_icon(button, "save", size=size)

    assert not button.icon().isNull()
    assert button.iconSize() == QSize(size, size)


@pytest.mark.parametrize("size", [0, -1, -18])
def test_set_button_icon_rejects_invalid_size(qtbot, size):
    button = QPushButton()
    qtbot.addWidget(button)

    with pytest.raises(ValueError, match="Icon size must be positive"):
        set_button_icon(button, "save", size=size)

    assert button.icon().isNull()


def test_set_button_icon_rejects_unknown_icon(qtbot):
    button = QPushButton()
    qtbot.addWidget(button)

    with pytest.raises(ValueError, match="Unknown icon"):
        set_button_icon(button, "unknown-icon")

    assert button.icon().isNull()


def test_set_button_icon_preserves_enabled_state(qtbot):
    button = QPushButton()
    qtbot.addWidget(button)
    button.setEnabled(False)

    set_button_icon(button, "save")

    assert not button.isEnabled()


def test_set_button_icon_preserves_tooltip(qtbot):
    button = QPushButton()
    qtbot.addWidget(button)
    button.setToolTip("Save account changes")

    set_button_icon(button, "save")

    assert button.toolTip() == "Save account changes"