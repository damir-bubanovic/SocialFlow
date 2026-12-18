"""Reusable visibility toggle for sensitive text fields."""

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QLineEdit, QPushButton, QWidget

from socialflow.ui.icons import get_icon


class PasswordVisibilityButton(QPushButton):
    """Toggle a sensitive text field between masked and visible."""

    visibility_changed = Signal(bool)

    def __init__(
        self,
        password_input: QLineEdit,
        parent: QWidget | None = None,
        *,
        secret_name: str = "password",
    ) -> None:
        super().__init__(parent)

        self._password_input = password_input
        self._secret_name = secret_name

        self.setFixedWidth(32)
        self.setIconSize(QSize(16, 16))
        self.setAutoDefault(False)
        self.setDefault(False)

        self.clicked.connect(self.toggle_visibility)

        self.reset_visibility()

    @property
    def password_input(self) -> QLineEdit:
        """Return the associated sensitive text field."""
        return self._password_input

    @property
    def secret_name(self) -> str:
        """Return the descriptive name of the credential."""
        return self._secret_name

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
            get_icon("eye" if visible else "eye-off")
        )

        action = "Hide" if visible else "Show"
        description = f"{action} {self._secret_name}"

        self.setToolTip(description)
        self.setAccessibleName(description)

        self.visibility_changed.emit(visible)

    def reset_visibility(self) -> None:
        """Restore the secure masked state."""
        self.set_password_visible(False)