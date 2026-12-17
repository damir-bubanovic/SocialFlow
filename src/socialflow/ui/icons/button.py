"""Reusable icon configuration for Qt buttons."""

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractButton

from socialflow.ui.icons.provider import get_icon


DEFAULT_BUTTON_ICON_SIZE = 18


def set_button_icon(
    button: QAbstractButton,
    name: str,
    size: int = DEFAULT_BUTTON_ICON_SIZE,
    *,
    color: QColor | None = None,
) -> None:
    """Apply a consistently sized icon with an optional color."""
    if size <= 0:
        raise ValueError("Icon size must be positive")

    icon = get_icon(name, color=color)

    button.setIcon(icon)
    button.setIconSize(QSize(size, size))