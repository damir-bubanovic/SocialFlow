from dataclasses import dataclass

from PySide6.QtWidgets import QWidget

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)
from socialflow.ui.widgets.inline_notification import (
    InlineNotificationWidget,
)


@dataclass(frozen=True)
class VerificationStatusContext:
    """Identify the credential revision owning displayed feedback."""

    credential_key: str
    credential_revision: int
    presentation_id: int


class AccountStatus(InlineNotificationWidget):
    """Displays feedback about account operations."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._verification_context: (
            VerificationStatusContext | None
        ) = None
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
        """Return the ownership of displayed verification status."""
        return self._verification_context

    def bind_verification_context(
        self,
        credential_key: str,
        credential_revision: int,
        *,
        expected_generation: int | None = None,
    ) -> int | None:
        """Bind feedback only when its presentation is current."""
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
        """Clear feedback only when its identity matches."""
        context = self._verification_context

        if (
            context is None
            or context.presentation_id != presentation_id
        ):
            return False

        self.clear_status()

        return True

    def show_notification(
        self,
        severity: NotificationSeverity,
        message: str,
    ) -> None:
        """Present new feedback and release previous ownership."""
        self._presentation_generation += 1
        self._verification_context = None

        super().show_notification(severity, message)

    def clear_notification(self) -> None:
        """Dismiss feedback and invalidate its ownership."""
        self._presentation_generation += 1
        self._verification_context = None

        super().clear_notification()

    def show_success(self) -> None:
        """Display a successful account operation status."""
        self.show_notification(
            NotificationSeverity.SUCCESS,
            "Account added.",
        )

    def show_error(self) -> None:
        """Display a failed account operation status."""
        self.show_notification(
            NotificationSeverity.ERROR,
            "Account could not be added.",
        )

    def show_removed(self) -> None:
        """Display a successful account removal status."""
        self.show_notification(
            NotificationSeverity.SUCCESS,
            "Account removed.",
        )

    def show_remove_error(self) -> None:
        """Display a failed account removal status."""
        self.show_notification(
            NotificationSeverity.ERROR,
            "Account could not be removed.",
        )

    def clear_status(self) -> None:
        """Clear the current account status."""
        self.clear_notification()

    def show_updated(self) -> None:
        """Display a successful account update status."""
        self.show_notification(
            NotificationSeverity.SUCCESS,
            "Account updated.",
        )

    def show_connection_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display the result of connection verification."""
        severity = (
            NotificationSeverity.SUCCESS
            if result.is_connected
            else NotificationSeverity.ERROR
        )

        self.show_notification(
            severity,
            result.message,
        )

    def show_connection_error(self, message: str) -> None:
        """Display a connection verification error."""
        self.show_notification(
            NotificationSeverity.ERROR,
            message,
        )

    def show_info(self, message: str) -> None:
        """Display an informational account operation message."""
        self.show_notification(
            NotificationSeverity.INFO,
            message,
        )

    def show_progress(self, message: str) -> None:
        """Display an account operation in progress."""
        self.show_notification(
            NotificationSeverity.PROGRESS,
            message,
        )

    def show_warning(self, message: str) -> None:
        """Display an account operation warning."""
        self.show_notification(
            NotificationSeverity.WARNING,
            message,
        )

    def show_success_message(self, message: str) -> None:
        """Display a custom success message."""
        self.show_notification(
            NotificationSeverity.SUCCESS,
            message,
        )

    def show_error_message(self, message: str) -> None:
        """Display a custom error message."""
        self.show_notification(
            NotificationSeverity.ERROR,
            message,
        )