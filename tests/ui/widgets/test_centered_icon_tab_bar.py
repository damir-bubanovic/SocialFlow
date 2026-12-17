"""Tests for the reusable centered icon tab bar."""

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QTabBar

from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import CenteredIconTabBar


@pytest.fixture
def tab_bar(qtbot):
    widget = CenteredIconTabBar()
    widget.setIconSize(QSize(18, 18))

    widget.addTab(get_icon("posts"), "Posts")
    widget.addTab(get_icon("accounts"), "Accounts")
    widget.addTab(get_icon("settings"), "Settings")

    qtbot.addWidget(widget)
    widget.resize(900, 40)
    widget.show()

    return widget


def test_centered_icon_tab_bar_is_native_tab_bar(tab_bar):
    assert isinstance(tab_bar, QTabBar)


def test_centered_icon_tab_bar_preserves_tab_count(tab_bar):
    assert tab_bar.count() == 3


def test_centered_icon_tab_bar_defaults_to_first_tab(tab_bar):
    assert tab_bar.currentIndex() == 0


def test_centered_icon_tab_bar_preserves_expanding_tabs(tab_bar):
    assert tab_bar.expanding()

    widths = [
        tab_bar.tabRect(index).width()
        for index in range(tab_bar.count())
    ]

    assert max(widths) - min(widths) <= 1


@pytest.mark.parametrize("index", [0, 1, 2])
def test_centered_icon_tab_bar_supports_mouse_selection(
    qtbot,
    tab_bar,
    index,
):
    qtbot.mouseClick(
        tab_bar,
        Qt.MouseButton.LeftButton,
        pos=tab_bar.tabRect(index).center(),
    )

    assert tab_bar.currentIndex() == index


def test_centered_icon_tab_bar_emits_current_changed(
    qtbot,
    tab_bar,
):
    with qtbot.waitSignal(
        tab_bar.currentChanged,
        timeout=1000,
    ) as signal:
        tab_bar.setCurrentIndex(1)

    assert signal.args == [1]


def test_centered_icon_tab_bar_supports_keyboard_navigation(
    qtbot,
    tab_bar,
):
    tab_bar.setFocus()

    qtbot.keyClick(tab_bar, Qt.Key.Key_Right)
    assert tab_bar.currentIndex() == 1

    qtbot.keyClick(tab_bar, Qt.Key.Key_Left)
    assert tab_bar.currentIndex() == 0


def test_centered_icon_tab_bar_prevents_disabled_tab_selection(
    qtbot,
    tab_bar,
):
    tab_bar.setTabEnabled(1, False)

    qtbot.mouseClick(
        tab_bar,
        Qt.MouseButton.LeftButton,
        pos=tab_bar.tabRect(1).center(),
    )

    assert tab_bar.currentIndex() == 0


def test_centered_icon_tab_bar_renders_without_icons(
    qtbot,
):
    widget = CenteredIconTabBar()
    widget.addTab("Text only")

    qtbot.addWidget(widget)
    widget.resize(300, 40)
    widget.show()

    assert not widget.grab().isNull()


@pytest.mark.parametrize("index", [0, 1, 2])
def test_centered_icon_tab_bar_renders_selected_tabs(
    tab_bar,
    index,
):
    tab_bar.setCurrentIndex(index)

    assert not tab_bar.grab().isNull()


def test_centered_icon_tab_bar_renders_disabled_tabs(tab_bar):
    tab_bar.setTabEnabled(1, False)

    assert not tab_bar.grab().isNull()


def test_centered_icon_tab_bar_renders_empty_tab_bar(qtbot):
    widget = CenteredIconTabBar()
    qtbot.addWidget(widget)

    widget.resize(300, 40)
    widget.show()

    assert widget.count() == 0
    assert not widget.grab().isNull()