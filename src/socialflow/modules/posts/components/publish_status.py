from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.posts.services.publish_result import (
    PublishResult,
)
from socialflow.modules.posts.components.publishing_error_formatter import (
    PublishingErrorFormatter,
)
from socialflow.ui.widgets.inline_notification import (
    InlineNotificationWidget,
)


class PublishStatus(InlineNotificationWidget):
    """Displays styled feedback about publishing activity."""

    def _show_status(
        self,
        severity: NotificationSeverity,
        message: str,
        *,
        auto_dismiss: bool = False,
    ) -> None:
        """Display feedback using the shared notification appearance."""
        self.show_notification(severity, message)

        if not auto_dismiss:
            self._dismissal_timer.stop()

        self.dismiss_button.setVisible(
            severity is not NotificationSeverity.PROGRESS
        )

    def set_text(
        self,
        text: str,
        *,
        severity: NotificationSeverity = NotificationSeverity.PROGRESS,
    ) -> None:
        """Replace feedback and cancel any previous dismissal."""
        if not text:
            self.clear_status()
            return

        self._show_status(severity, text)

    def show_success(self) -> None:
        """Display a successful publishing request status."""
        self._show_status(
            NotificationSeverity.SUCCESS,
            "Publish request completed.",
            auto_dismiss=True,
        )

    def show_error(self) -> None:
        """Display a failed publishing request status."""
        self._show_status(
            NotificationSeverity.ERROR,
            "Publish request failed.",
        )

    def show_results(
        self,
        results: tuple[PublishResult, ...],
    ) -> None:
        """Display publishing results for individual accounts."""
        if not results:
            self.clear_status()
            return

        lines = []

        for result in results:
            if result.succeeded:
                outcome = "Published"
            elif result.outcome_unknown:
                outcome = "Unconfirmed"
            else:
                outcome = "Failed"

            if result.succeeded and result.persistence_error is not None:
                outcome = (
                    "Published — Warning: local publication "
                    "history could not be saved."
                )

            if result.succeeded and result.cleanup_error is not None:
                outcome += " — Warning: resource cleanup is incomplete."

            if not result.succeeded and result.error is not None:
                message = PublishingErrorFormatter.format(result)
                outcome = f"{outcome}: {message}"

            lines.append(f"{result.account.name} — {outcome}")

        if any(
            not result.succeeded and not result.outcome_unknown
            for result in results
        ):
            severity = NotificationSeverity.ERROR

        elif any(
            result.outcome_unknown
            or result.persistence_error is not None
            or result.cleanup_error is not None
            for result in results
        ):
            severity = NotificationSeverity.WARNING

        else:
            severity = NotificationSeverity.SUCCESS

        self._show_status(
            severity,
            "\n".join(lines),
            auto_dismiss=(
                severity is NotificationSeverity.SUCCESS
            ),
        )

    def clear_status(self) -> None:
        """Clear the current publishing status."""
        self.clear_notification()