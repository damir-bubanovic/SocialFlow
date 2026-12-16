"""Reusable visibility toggle for sensitive text fields."""

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QLineEdit, QPushButton, QWidget

from socialflow.ui.icons import get_icon


class PasswordVisibilityButton(QPushButton):
    """Toggle a sensitive text field between masked and visible."""

    def __init__(
        self,
        password_input: QLineEdit,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._password_input = password_input

        self.setFixedWidth(32)
        self.setIconSize(QSize(18, 18))
        self.setAutoDefault(False)
        self.setDefault(False)

        self.clicked.connect(self.toggle_visibility)

        self.reset_visibility()

    def toggle_visibility(self) -> None:
        """Toggle the current visibility state."""
        self.set_password_visible(
            self._password_input.echoMode()
            != QLineEdit.EchoMode.Normal
        )

    def set_password_visible(self, visible: bool) -> None:
        """Set visibility and synchronize the button appearance."""
        self._password_input.setEchoMode(
            QLineEdit.EchoMode.Normal
            if visible
            else QLineEdit.EchoMode.Password
        )

        self.setIcon(
            get_icon("eye-off" if visible else "eye")
        )

        description = "Hide password" if visible else "Show password"

        self.setToolTip(description)
        self.setAccessibleName(description)

    def reset_visibility(self) -> None:
        """Restore the secure masked state."""
        self.set_password_visible(False)