"""Reusable, palette-aware tooltip styling."""

from html import escape

from PySide6.QtWidgets import QWidget


_TOOLTIP_STYLE = """
QToolTip {
    background-color: palette(window);
    color: palette(window-text);
    border: 1px solid palette(mid);
    padding: 5px 7px;
    min-width: 220px;
}
""".strip()


def set_styled_tooltip(
    widget: QWidget,
    text: str,
    *,
    hint: str | None = None,
) -> None:
    """Apply a styled tooltip with an optional secondary hint."""
    main_text = escape(text).replace("\n", "<br>")
    content = main_text

    if hint:
        hint_text = escape(hint).replace("\n", "<br>")
        content += f"<br><small><i>{hint_text}</i></small>"

    widget.setToolTip(f"<qt>{content}</qt>")

    existing_style = widget.styleSheet()

    if _TOOLTIP_STYLE not in existing_style:
        widget.setStyleSheet(
            f"{existing_style}\n{_TOOLTIP_STYLE}".strip()
        )