"""Centralized SVG icons for the SocialFlow interface."""

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication


_ICON_PATHS: dict[str, str] = {
    "eye": (
        '<path d="M2 12s3.5-7 10-7 10 7 10 7'
        '-3.5 7-10 7-10-7-10-7Z"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "eye-off": (
        '<path d="M10.7 5.1A11 11 0 0 1 12 5'
        'c6.5 0 10 7 10 7a13 13 0 0 1-1.7 2.5"/>'
        '<path d="M6.5 6.5C3.6 8.6 2 12 2 12'
        's3.5 7 10 7a10 10 0 0 0 5.5-1.5"/>'
        '<path d="M10 10a2.8 2.8 0 0 0 4 4"/>'
        '<path d="m3 3 18 18"/>'
    ),
}


def get_icon(name: str, size: int = 18) -> QIcon:
    """Return an SVG icon using the current application palette."""
    if name not in _ICON_PATHS:
        raise ValueError(f"Unknown icon: {name}")

    if size <= 0:
        raise ValueError("Icon size must be positive")

    color = QApplication.palette().color(
        QPalette.ColorRole.ButtonText
    ).name()

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        f'{_ICON_PATHS[name]}'
        '</svg>'
    )

    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))

    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2.0)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    try:
        renderer.render(painter)
    finally:
        painter.end()

    return QIcon(pixmap)