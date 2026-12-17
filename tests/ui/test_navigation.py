import pytest
from PySide6.QtCore import QSize

from socialflow.ui.icons import get_icon
from socialflow.ui.navigation import Navigation


def test_navigation_has_expected_sections(qtbot) -> None:
    navigation = Navigation()
    qtbot.addWidget(navigation)

    assert navigation.tab_bar.count() == 3
    assert navigation.tab_bar.tabText(Navigation.POSTS_INDEX) == "Posts"
    assert navigation.tab_bar.tabText(Navigation.ACCOUNTS_INDEX) == "Accounts"
    assert navigation.tab_bar.tabText(Navigation.SETTINGS_INDEX) == "Settings"


def test_posts_is_default_navigation_section(qtbot) -> None:
    navigation = Navigation()
    qtbot.addWidget(navigation)

    assert navigation.tab_bar.currentIndex() == Navigation.POSTS_INDEX

@pytest.mark.parametrize(
    ("index", "icon_name"),
    [
        (Navigation.POSTS_INDEX, "posts"),
        (Navigation.ACCOUNTS_INDEX, "accounts"),
        (Navigation.SETTINGS_INDEX, "settings"),
    ],
)
def test_navigation_uses_expected_icons(
    qtbot,
    index,
    icon_name,
) -> None:
    navigation = Navigation()
    qtbot.addWidget(navigation)

    expected_size = QSize(18, 18)
    icon = navigation.tab_bar.tabIcon(index)

    assert navigation.tab_bar.iconSize() == expected_size
    assert not icon.isNull()
    assert (
        icon.pixmap(expected_size).toImage()
        == get_icon(icon_name).pixmap(expected_size).toImage()
    )