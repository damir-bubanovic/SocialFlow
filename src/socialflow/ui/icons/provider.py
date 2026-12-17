"""Centralized icon provider for the SocialFlow interface."""

import qtawesome as qta
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QApplication


_ICON_NAMES: dict[str, str] = {
    "eye": "fa6.eye",
    "eye-off": "fa6.eye-slash",
    "search": "fa6s.magnifying-glass",
    "user-plus": "fa6s.user-plus",
    "plus": "fa6s.plus",
    "save": "fa6s.floppy-disk",
    "trash": "fa6s.trash-can",
    "plug": "fa6s.plug",
    "posts": "fa6s.file-pen",
    "accounts": "fa6s.users",
    "settings": "fa6s.gear",
    "close": "fa6s.xmark",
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