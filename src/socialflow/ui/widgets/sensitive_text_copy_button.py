"""Reusable copy control for revealed sensitive text."""

from shiboken6 import isValid
from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QClipboard
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QPushButton,
    QWidget,
)

from socialflow.ui.icons import set_button_icon
from socialflow.ui.widgets.password_visibility_button import (
    PasswordVisibilityButton,
)


COPY_FEEDBACK_MS = 1500


class SensitiveTextCopyButton(QPushButton):
    """Copy sensitive text only when it is revealed."""

    def __init__(
        self,
        visibility_button: PasswordVisibilityButton,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._secret_input = visibility_button.password_input
        self._secret_name = visibility_button.secret_name

        self.setFixedWidth(32)
        self.setAutoDefault(False)
        self.setDefault(False)

        self.setAccessibleName(
            f"Copy {self._secret_name}"
        )

        self._feedback_timer = QTimer(self)
        self._feedback_timer.setSingleShot(True)
        self._feedback_timer.timeout.connect(
            self._sync_enabled_state
        )

        self.clicked.connect(self.copy_secret)

        visibility_button.visibility_changed.connect(
            self._sync_enabled_state
        )

        self._secret_input.textChanged.connect(
            self._sync_enabled_state
        )

        self._secret_input.installEventFilter(self)

        self._sync_enabled_state()

    def _has_live_controls(self) -> bool:
        """Check that the widget and its associated controls are valid."""
        if not isValid(self):
            return False

        secret_input = getattr(self, "_secret_input", None)
        feedback_timer = getattr(self, "_feedback_timer", None)
        secret_name = getattr(self, "_secret_name", None)

        return (
                secret_input is not None
                and feedback_timer is not None
                and secret_name is not None
                and isValid(secret_input)
                and isValid(feedback_timer)
        )

    def _can_copy(self) -> bool:
        """Return whether the current credential can be copied."""
        return (
                self._has_live_controls()
                and self._secret_input.isEnabled()
                and self._secret_input.echoMode()
                == QLineEdit.EchoMode.Normal
                and bool(self._secret_input.text().strip())
        )

    def _sync_enabled_state(self) -> None:
        """Synchronize availability and reset temporary feedback."""
        if not self._has_live_controls():
            return

        self._feedback_timer.stop()

        set_button_icon(self, "copy", size=16)

        self.setEnabled(self._can_copy())

        if (
            self._secret_input.echoMode()
            != QLineEdit.EchoMode.Normal
        ):
            self.setToolTip(
                f"Show {self._secret_name} before copying"
            )
        else:
            self.setToolTip(
                f"Copy {self._secret_name}"
            )

    def copy_secret(self) -> None:
        """Copy the revealed credential to the system clipboard."""
        if not self._can_copy():
            self._sync_enabled_state()
            return

        if not self.isEnabled():
            return

        QApplication.clipboard().setText(
            self._secret_input.text(),
            QClipboard.Mode.Clipboard,
        )

        set_button_icon(
            self,
            "status-success",
            size=16,
        )

        self.setToolTip(
            f"{self._secret_name.capitalize()} copied to clipboard"
        )

        self._feedback_timer.start(COPY_FEEDBACK_MS)

    def eventFilter(
        self,
        watched: QObject,
        event: QEvent,
    ) -> bool:
        """Observe enabled changes without accessing incomplete state."""
        if not isValid(self) or not isValid(watched):
            return False

        if (
                event.type() == QEvent.Type.EnabledChange
                and watched is getattr(self, "_secret_input", None)
        ):
            self._sync_enabled_state()

        return super().eventFilter(watched, event)