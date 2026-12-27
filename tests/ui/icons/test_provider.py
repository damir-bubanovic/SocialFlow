"""Tests for the centralized icon provider."""

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from socialflow.ui.icons import get_icon


pytestmark = pytest.mark.usefixtures("qapp")
ICON_NAMES = (
    "eye",
    "eye-off",
    "copy",
    "search",
    "user-plus",
    "plus",
    "save",
    "trash",
    "plug",
    "posts",
    "accounts",
    "settings",
    "close",
    "retry",
    "folder-plus",
    "images",
    "tag",
    "clear",
    "image-plus",
    "refresh",
    "restore",
    "publish",
    "info",
    "status-success",
    "status-error",
    "status-warning",
    "status-progress",
    "bold",
    "italic",
    "underline",
    "strikethrough",
    "undo",
    "redo",
    "align-left",
    "align-center",
    "align-right",
    "align-justify",
    "list-bulleted",
    "list-numbered",
    "text-color",
    "text-highlight",
    "link",
    "unlink",
)


@pytest.mark.parametrize("name", ICON_NAMES)
def test_get_icon_returns_valid_icon(name):
    icon = get_icon(name)

    assert isinstance(icon, QIcon)
    assert not icon.isNull()


def test_get_icon_rejects_unknown_name():
    with pytest.raises(ValueError, match="Unknown icon"):
        get_icon("unknown-icon")


@pytest.mark.parametrize("name", ICON_NAMES)
@pytest.mark.parametrize("size", [16, 18, 24, 32])
def test_get_icon_supports_multiple_render_sizes(name, size):
    pixmap = get_icon(name).pixmap(QSize(size, size))

    assert not pixmap.isNull()
    assert pixmap.deviceIndependentSize().width() == size
    assert pixmap.deviceIndependentSize().height() == size


@pytest.mark.parametrize("name", ICON_NAMES)
@pytest.mark.parametrize("size", [16, 18, 24, 32])
def test_icon_has_visible_content_and_transparent_background(
    name,
    size,
):
    image = get_icon(name).pixmap(QSize(size, size)).toImage()

    assert image.hasAlphaChannel()

    alpha_values = [
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    ]

    assert min(alpha_values) == 0
    assert max(alpha_values) > 0


@pytest.mark.parametrize("name", ICON_NAMES)
@pytest.mark.parametrize("size", [16, 18, 24, 32])
def test_icon_has_transparent_margins(name, size):
    image = get_icon(name).pixmap(QSize(size, size)).toImage()

    width = image.width()
    height = image.height()

    for x in range(width):
        assert image.pixelColor(x, 0).alpha() == 0
        assert image.pixelColor(x, height - 1).alpha() == 0

    for y in range(height):
        assert image.pixelColor(0, y).alpha() == 0
        assert image.pixelColor(width - 1, y).alpha() == 0


@pytest.mark.parametrize("name", ICON_NAMES)
@pytest.mark.parametrize("color_name", ["#202020", "#f0f0f0"])
def test_get_icon_uses_application_palette(name, color_name):
    original_palette = QApplication.palette()
    palette = QPalette(original_palette)
    expected_color = QColor(color_name)

    palette.setColor(
        QPalette.ColorRole.ButtonText,
        expected_color,
    )

    try:
        QApplication.setPalette(palette)

        image = get_icon(name).pixmap(QSize(48, 48)).toImage()

        opaque_colors = [
            image.pixelColor(x, y).name()
            for y in range(image.height())
            for x in range(image.width())
            if image.pixelColor(x, y).alpha() == 255
        ]

        assert opaque_colors
        assert set(opaque_colors) == {expected_color.name()}

    finally:
        QApplication.setPalette(original_palette)


def test_eye_icons_are_visually_distinct():
    size = QSize(24, 24)

    eye = get_icon("eye").pixmap(size).toImage()
    eye_off = get_icon("eye-off").pixmap(size).toImage()

    assert eye != eye_off

@pytest.mark.parametrize(
    "color_name",
    ("#166534", "#991b1b", "#92400e", "#1e40af", "#374151"),
)
def test_get_icon_uses_explicit_color(color_name: str) -> None:
    color = QColor(color_name)
    icon = get_icon("close", color=color)

    image = icon.pixmap(32, 32).toImage()

    opaque_colors = {
        image.pixelColor(x, y).name()
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha() == 255
    }

    assert opaque_colors == {color.name()}


def test_get_icon_rejects_invalid_color() -> None:
    with pytest.raises(ValueError, match="Icon color must be valid"):
        get_icon("close", color=QColor())

@pytest.mark.parametrize("name", ICON_NAMES)
def test_icon_supports_disabled_state(name: str) -> None:
    icon = get_icon(name)

    normal = icon.pixmap(32, 32, QIcon.Mode.Normal)
    disabled = icon.pixmap(32, 32, QIcon.Mode.Disabled)

    assert not normal.isNull()
    assert not disabled.isNull()
    assert normal.toImage() != disabled.toImage()