"""Centralized icon provider for the SocialFlow interface."""

import qtawesome as qta
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication


_ICON_NAMES: dict[str, str] = {
    "eye": "fa6.eye",
    "eye-off": "fa6.eye-slash",
    "copy": "fa6s.copy",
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
    "retry": "fa6s.rotate-right",
    "folder-plus": "fa6s.folder-plus",
    "images": "fa6s.images",
    "tag": "fa6s.tag",
    "clear": "fa6s.eraser",
    "image-plus": "fa6s.file-image",
    "refresh": "fa6s.arrows-rotate",
    "restore": "fa6s.trash-arrow-up",
    "publish": "fa6s.paper-plane",
    "info": "fa6s.circle-info",
    "status-success": "fa6s.circle-check",
    "status-error": "fa6s.circle-xmark",
    "status-warning": "fa6s.triangle-exclamation",
    "status-progress": "fa6s.hourglass-half",
}


def get_icon(
    name: str,
    *,
    color: QColor | None = None,
) -> QIcon:
    """Return a scalable icon using an explicit or palette color."""
    if name not in _ICON_NAMES:
        raise ValueError(f"Unknown icon: {name}")

    if color is None:
        color = QApplication.palette().color(
            QPalette.ColorRole.ButtonText
        )

    if not color.isValid():
        raise ValueError("Icon color must be valid")

    return qta.icon(
        _ICON_NAMES[name],
        color=color,
        scale_factor=0.75,
    )