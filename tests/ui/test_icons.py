"""Tests for the centralized SVG icon provider."""

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from socialflow.ui.icons import get_icon


@pytest.mark.parametrize("name", ["eye", "eye-off"])
def test_get_icon_returns_valid_icon(qapp, name):
    icon = get_icon(name)

    assert isinstance(icon, QIcon)
    assert not icon.isNull()


def test_get_icon_rejects_unknown_name(qapp):
    with pytest.raises(ValueError, match="Unknown icon"):
        get_icon("unknown-icon")


@pytest.mark.parametrize("size", [0, -1, -18])
def test_get_icon_rejects_invalid_size(qapp, size):
    with pytest.raises(ValueError, match="Icon size must be positive"):
        get_icon("eye", size)


@pytest.mark.parametrize("name", ["eye", "eye-off"])
@pytest.mark.parametrize("size", [16, 18, 24, 32])
def test_get_icon_supports_custom_size(qapp, name, size):
    icon = get_icon(name, size)
    pixmap = icon.pixmap(QSize(size, size))

    assert not pixmap.isNull()
    assert pixmap.deviceIndependentSize().width() == size
    assert pixmap.deviceIndependentSize().height() == size


@pytest.mark.parametrize("name", ["eye", "eye-off"])
def test_get_icon_preserves_transparent_background(qapp, name):
    image = get_icon(name, 24).pixmap(QSize(24, 24)).toImage()

    assert image.hasAlphaChannel()
    assert image.pixelColor(0, 0).alpha() == 0

    assert any(
        image.pixelColor(x, y).alpha() > 0
        for y in range(image.height())
        for x in range(image.width())
    )


@pytest.mark.parametrize("name", ["eye", "eye-off"])
@pytest.mark.parametrize("color_name", ["#202020", "#f0f0f0"])
def test_get_icon_uses_application_palette(qapp, name, color_name):
    original_palette = QApplication.palette()
    palette = QPalette(original_palette)
    expected_color = QColor(color_name)

    palette.setColor(
        QPalette.ColorRole.ButtonText,
        expected_color,
    )

    try:
        QApplication.setPalette(palette)

        image = get_icon(name, 48).pixmap(QSize(48, 48)).toImage()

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