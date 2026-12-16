"""Centralized icon provider for the SocialFlow interface."""

import qtawesome as qta
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QApplication


_ICON_NAMES: dict[str, str] = {
    "eye": "fa6.eye",
    "eye-off": "fa6.eye-slash",
}


def get_icon(name: str) -> QIcon:
    """Return a scalable icon using the current application palette."""
    if name not in _ICON_NAMES:
        raise ValueError(f"Unknown icon: {name}")

    color = QApplication.palette().color(
        QPalette.ColorRole.ButtonText
    )

    return qta.icon(
        _ICON_NAMES[name],
        color=color,
        scale_factor=0.75,
    )