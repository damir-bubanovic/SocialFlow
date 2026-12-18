"""Tests for the shared tooltip styling helper."""

from PySide6.QtWidgets import QWidget

from socialflow.ui.widgets.styled_tooltip import set_styled_tooltip


def test_styled_tooltip_formats_main_text_and_hint(qtbot):
    widget = QWidget()
    qtbot.addWidget(widget)

    set_styled_tooltip(
        widget,
        "Primary text",
        hint="Secondary hint",
    )

    assert widget.toolTip() == (
        "<qt>Primary text<br><small><i>Secondary hint</i></small></qt>"
    )

    assert "background-color: palette(window)" in widget.styleSheet()
    assert "color: palette(window-text)" in widget.styleSheet()


def test_styled_tooltip_escapes_text_and_supports_no_hint(qtbot):
    widget = QWidget()
    qtbot.addWidget(widget)

    set_styled_tooltip(widget, "<example> & text\nNext line")

    assert widget.toolTip() == (
        "<qt>&lt;example&gt; &amp; text<br>Next line</qt>"
    )


def test_styled_tooltip_preserves_existing_style_without_duplication(qtbot):
    widget = QWidget()
    qtbot.addWidget(widget)

    original_style = "QWidget { border: 0px; }"
    widget.setStyleSheet(original_style)

    set_styled_tooltip(widget, "First")

    first_style = widget.styleSheet()

    set_styled_tooltip(widget, "Second", hint="More")

    assert original_style in widget.styleSheet()
    assert widget.styleSheet() == first_style
    assert widget.styleSheet().count("QToolTip {") == 1
    assert "Second" in widget.toolTip()