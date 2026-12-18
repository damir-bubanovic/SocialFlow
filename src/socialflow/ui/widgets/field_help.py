"""Reusable, accessible help controls for individual form fields."""

from dataclasses import dataclass

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from socialflow.ui.icons import set_button_icon
from socialflow.ui.widgets.styled_tooltip import set_styled_tooltip


@dataclass(frozen=True, slots=True)
class FieldHelp:
    """Static help content supplied by the owning feature."""

    tooltip: str
    details: str
    documentation_url: str | None = None


class FieldHelpButton(QToolButton):
    """Show short and detailed field help."""

    def __init__(
        self,
        field_name: str,
        help_content: FieldHelp,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._field_name = field_name
        self._help_content = help_content

        set_button_icon(self, "info", size=16)

        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        set_styled_tooltip(
            self,
            help_content.tooltip,
            hint="Click for details.",
        )
        self.setAccessibleName(f"Help: {field_name}")
        self.setAccessibleDescription(help_content.tooltip)

        self.clicked.connect(self.show_help)

    def show_help(self) -> None:
        """Open a window-modal, read-only help dialog."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Help: {self._field_name}")
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setMinimumWidth(380)

        details = QLabel(self._help_content.details, dialog)
        details.setTextFormat(Qt.TextFormat.PlainText)
        details.setWordWrap(True)
        details.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )

        layout = QVBoxLayout(dialog)
        layout.addWidget(details)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close,
            dialog,
        )

        if self._help_content.documentation_url is not None:
            url = QUrl(self._help_content.documentation_url)

            # Help links are supplied by feature code, never form input.
            if url.isValid() and url.scheme() == "https" and url.host():
                documentation = buttons.addButton(
                    "Read documentation",
                    QDialogButtonBox.ButtonRole.ActionRole,
                )

                documentation.setAutoDefault(False)
                documentation.clicked.connect(
                    lambda: QDesktopServices.openUrl(url)
                )

        close_button = buttons.button(
            QDialogButtonBox.StandardButton.Close
        )
        close_button.setDefault(True)

        buttons.rejected.connect(dialog.reject)

        layout.addWidget(buttons)
        dialog.open()


class FieldHelpLabel(QWidget):
    """A form label with an adjacent information button."""

    def __init__(
        self,
        text: str,
        help_content: FieldHelp,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.label = QLabel(text, self)
        self.label.setTextFormat(Qt.TextFormat.PlainText)

        self.help_button = FieldHelpButton(
            text,
            help_content,
            self,
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        layout.addWidget(self.label)
        layout.addWidget(self.help_button)
        layout.addStretch()