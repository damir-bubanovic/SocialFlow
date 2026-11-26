
from dataclasses import dataclass

from PySide6.QtWidgets import QLabel, QWidget

from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)


@dataclass(frozen=True)
class VerificationStatusContext:
    """Identify the credential revision owning displayed feedback."""

    credential_key: str
    credential_revision: int
    presentation_id: int


class AccountStatus(QLabel):
    """Displays feedback about account operations."""

    _STATUS_STYLES = {
        "success": (
            "color: #166534;"
            "background-color: #dcfce7;"
            "border: 1px solid #86efac;"
        ),
        "error": (
            "color: #991b1b;"
            "background-color: #fee2e2;"
            "border: 1px solid #fca5a5;"
        ),
        "warning": (
            "color: #92400e;"
            "background-color: #fef3c7;"
            "border: 1px solid #fcd34d;"
        ),
        "info": (
            "color: #1e40af;"
            "background-color: #dbeafe;"
            "border: 1px solid #93c5fd;"
        ),
        "progress": (
            "color: #374151;"
            "background-color: #f3f4f6;"
            "border: 1px solid #d1d5db;"
        ),
    }

    def setProperty(self, name: str, value: object) -> bool:
        """Refresh notification styling when the status changes."""
        changed = super().setProperty(name, value)

        if name == "status":
            status = str(value)
            style = self._STATUS_STYLES.get(status)

            if style is None:
                self.setStyleSheet("")
                self.setVisible(bool(self.text()))
            else:
                self.setStyleSheet(
                    f"QLabel {{"
                    f"{style}"
                    "border-radius: 6px;"
                    "padding: 8px 12px;"
                    "font-weight: 500;"
                    "}"
                )
                self.setVisible(True)

        return changed

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._verification_context: VerificationStatusContext | None = None
        self._presentation_id = 0
        self._presentation_generation = 0

        self.clear_status()

    @property
    def presentation_generation(self) -> int:
        """Identify the latest status presentation."""
        return self._presentation_generation

    @property
    def verification_context(
        self,
    ) -> VerificationStatusContext | None:
        """Return the ownership of the displayed verification status."""
        return self._verification_context

    def bind_verification_context(
        self,
        credential_key: str,
        credential_revision: int,
        *,
        expected_generation: int | None = None,
    ) -> int | None:
        """Bind feedback only when its presentation is still current."""
        if (
            expected_generation is not None
            and expected_generation != self._presentation_generation
        ):
            return None

        self._presentation_id += 1

        self._verification_context = VerificationStatusContext(
            credential_key=credential_key,
            credential_revision=credential_revision,
            presentation_id=self._presentation_id,
        )

        return self._presentation_id

    def invalidate_verification_context(
        self,
        presentation_id: int,
    ) -> bool:
        """Clear feedback only when its presentation identity matches."""
        context = self._verification_context

        if (
            context is None
            or context.presentation_id != presentation_id
        ):
            return False

        self.clear_status()

        return True

    def show_success(self) -> None:
        """Display a successful account operation status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("Account added.")
        self.setProperty("status", "success")

    def show_error(self) -> None:
        """Display a failed account operation status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("Account could not be added.")
        self.setProperty("status", "error")

    def show_removed(self) -> None:
        """Display a successful account removal status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("Account removed.")
        self.setProperty("status", "success")

    def show_remove_error(self) -> None:
        """Display a failed account removal status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("Account could not be removed.")
        self.setProperty("status", "error")

    def clear_status(self) -> None:
        """Clear the current account status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("")
        self.setProperty("status", "")

    def show_updated(self) -> None:
        """Display a successful account update status."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText("Account updated.")
        self.setProperty("status", "success")

    def show_connection_result(self, result: ConnectionResult) -> None:
        """Display the result of account connection verification."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(result.message)
        self.setProperty(
            "status",
            "success" if result.is_connected else "error",
        )

    def show_connection_error(self, message: str) -> None:
        """Display a connection verification error."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "error")

    def show_info(self, message: str) -> None:
        """Display an informational account operation message."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "info")

    def show_progress(self, message: str) -> None:
        """Display an account operation in progress."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "progress")

    def show_warning(self, message: str) -> None:
        """Display an account operation warning."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "warning")

    def show_success_message(self, message: str) -> None:
        """Display a custom success message."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "success")

    def show_error_message(self, message: str) -> None:
        """Display a custom error message."""
        self._presentation_generation += 1
        self._verification_context = None
        self.setText(message)
        self.setProperty("status", "error")

