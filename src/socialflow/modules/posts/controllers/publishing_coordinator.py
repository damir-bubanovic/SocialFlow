from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QPushButton

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.components.publish_status import PublishStatus
from socialflow.modules.posts.controllers.publishing_controller import (
    PublishingController,
)
from socialflow.modules.posts.controllers.publishing_preparation import (
    PublishingPreparation,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.services.build_retry_request import BuildRetryRequest
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.components.publishing_error_formatter import (
    PublishingErrorFormatter,
)


class PublishingCoordinator(QObject):
    """Coordinate publishing operations, feedback and selective retries."""

    def __init__(
        self,
        *,
        publish_post: PublishPost,
        publish_status: PublishStatus,
        retry_failed_button: QPushButton,
        set_publishing_busy: Callable[[bool], None],
        facebook_assisted_instagram: Callable[[], bool],
        get_wordpress_tag_preparation: Callable[
            [], PublishingPreparation
        ],
        refresh_recent_publications: Callable[[], None],
        emit_notification: Callable[[Notification], None],
        publishing_finished: Callable[[], None],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._publish_status = publish_status
        self._retry_failed_button = retry_failed_button
        self._set_publishing_busy = set_publishing_busy
        self._facebook_assisted_instagram = facebook_assisted_instagram
        self._get_wordpress_tag_preparation = get_wordpress_tag_preparation
        self._refresh_recent_publications = refresh_recent_publications
        self._emit_notification = emit_notification
        self._publishing_finished = publishing_finished

        self._publishing_controller = PublishingController(
            publish_post,
            self,
        )
        self._publishing_controller.progress.connect(
            self._on_publish_progress
        )
        self._publishing_controller.result_ready.connect(
            self._on_publish_results
        )
        self._publishing_controller.error_occurred.connect(
            self._on_publish_error
        )
        self._publishing_controller.finished.connect(
            self._on_publishing_finished
        )
        self._publishing_controller.finished.connect(
            self._publishing_finished
        )
        self._publishing_completed = 0
        self._publishing_total = 0
        self._last_publish_request: PublishRequest | None = None
        self._last_publish_results: tuple[PublishResult, ...] = ()

    @property
    def is_running(self) -> bool:
        """Report whether background publishing is active."""
        return self._publishing_controller.is_running

    def invalidate_retry(self) -> None:
        """Discard retry state when the draft changes."""
        self._last_publish_request = None
        self._last_publish_results = ()
        self._retry_failed_button.setEnabled(False)

    def notify(
        self,
        severity: NotificationSeverity,
        title: str,
        message: str,
    ) -> None:
        """Emit credential-safe publishing feedback."""
        self._emit_notification(
            Notification(
                severity=severity,
                title=title,
                message=message,
                source="publishing",
            )
        )

    def _notify_publishing_results(
        self,
        results: tuple[PublishResult, ...],
    ) -> None:
        """Report the aggregate outcome without exposing raw errors."""
        total = len(results)

        if total == 0:
            self.notify(
                NotificationSeverity.ERROR,
                "Publishing outcome unavailable",
                "Publishing returned no account results.",
            )
            return

        succeeded = sum(result.succeeded for result in results)
        unconfirmed = sum(result.outcome_unknown for result in results)
        failed = total - succeeded - unconfirmed

        history_failed = sum(
            result.succeeded
            and result.persistence_error is not None
            for result in results
        )

        cleanup_failed = sum(
            result.cleanup_error is not None
            for result in results
        )

        message = (
            f"Published successfully to {succeeded} of "
            f"{total} accounts."
        )

        if failed:
            message += f" Failed accounts: {failed}."

        if unconfirmed:
            message += (
                f" Unconfirmed accounts: {unconfirmed}."
                " Check the destination accounts before publishing again "
                "to avoid duplicate posts."
            )

        if history_failed:
            message += (
                " Local publication history could not be saved "
                f"for {history_failed} accounts."
            )

        if cleanup_failed:
            message += (
                " Resource cleanup is incomplete "
                f"for {cleanup_failed} accounts."
            )

        credential_messages: list[str] = []

        for result in results:
            guidance = PublishingErrorFormatter.credential_message(
                result
            )

            if guidance is not None and guidance not in credential_messages:
                credential_messages.append(guidance)

        if credential_messages:
            message += " " + " ".join(credential_messages)

        if unconfirmed:
            severity = NotificationSeverity.WARNING
            title = "Publishing outcome unconfirmed"
        elif succeeded == 0:
            severity = NotificationSeverity.ERROR
            title = "Publishing failed"
        elif failed:
            severity = NotificationSeverity.WARNING
            title = "Publishing partially completed"
        elif history_failed or cleanup_failed:
            severity = NotificationSeverity.WARNING
            title = "Publishing completed with warnings"
        else:
            severity = NotificationSeverity.SUCCESS
            title = "Publishing completed"

        self.notify(
            severity,
            title,
            message,
        )

    def start(self, request: PublishRequest) -> None:
        """Start a publishing operation with shared UI handling."""
        self._publishing_completed = 0
        self._publishing_total = len(request.accounts)

        self._set_publishing_busy(True)
        self._retry_failed_button.setEnabled(False)

        self._publish_status.set_text(
            f"Publishing 0 of {self._publishing_total} accounts..."
        )

        self.notify(
            NotificationSeverity.PROGRESS,
            "Publishing started",
            f"Publishing to {self._publishing_total} accounts.",
        )

        self._publishing_controller.start(request)

    def is_busy(self) -> bool:
        """Check whether publishing or WordPress tag processing is active."""
        preparation = self._get_wordpress_tag_preparation()

        if preparation.is_shutting_down:
            return True

        if preparation.has_pending_request:
            return True

        if self._publishing_controller.is_running:
            return True

        if preparation.is_preparing:
            return True

        if preparation.is_creating:
            return True

        return False

    def retry_failed(self) -> None:
        """Retry only accounts that failed in the previous operation."""
        if self.is_busy():
            return

        retry_request = self.build_failed_retry_request()
        if retry_request is None:
            return

        self._last_publish_request = retry_request
        self._last_publish_results = ()

        self._get_wordpress_tag_preparation().begin(retry_request)

    def publish(
            self,
            request: PublishRequest,
    ) -> None:
        """Start a new publishing operation."""
        if self.is_busy():
            return

        self._last_publish_request = request
        self._last_publish_results = ()

        self._get_wordpress_tag_preparation().begin(request)

    def build_failed_retry_request(self) -> PublishRequest | None:
        """Build a retry request for eligible failed accounts."""
        if self._last_publish_request is None:
            return None

        if not self._last_publish_results:
            return None

        return BuildRetryRequest.execute(
            self._last_publish_request,
            self._last_publish_results,
            facebook_assisted_instagram=(
                self._facebook_assisted_instagram()
            ),
        )

    def _on_publish_progress(self, result: PublishResult) -> None:
        """Display progress and the outcome of the completed account."""
        if self._get_wordpress_tag_preparation().is_shutting_down:
            return

        self._publishing_completed += 1

        if result.succeeded:
            outcome = "Published"
        elif result.outcome_unknown:
            outcome = "Unconfirmed"
        else:
            outcome = "Failed"

        self._publish_status.set_text(
            f"Publishing {self._publishing_completed} "
            f"of {self._publishing_total} accounts...\n"
            f"{result.account.name} — {outcome}"
        )

    def _on_publish_results(
            self,
            results: tuple[PublishResult, ...],
    ) -> None:
        """Store publishing results and refresh the interface."""
        if self._get_wordpress_tag_preparation().is_shutting_down:
            return

        self._last_publish_results = results

        retry_request = self.build_failed_retry_request()

        self._retry_failed_button.setEnabled(
            retry_request is not None
        )

        self._publish_status.show_results(results)

        if (
                self._last_publish_request is not None
                and self._facebook_assisted_instagram()
        ):
            retry_accounts = (
                retry_request.accounts
                if retry_request is not None
                else ()
            )

            instagram_retry_blocked = any(
                result.retry_eligible
                and result.account.destination
                is PublishingDestination.INSTAGRAM
                and result.account in self._last_publish_request.accounts
                and result.account not in retry_accounts
                for result in results
            )

            if instagram_retry_blocked:
                self._publish_status.set_text(
                    f"{self._publish_status.text()}\n\n"
                    "Instagram cannot be retried without an eligible "
                    "Facebook photo publication.",
                    severity=NotificationSeverity.ERROR,
                )

        self._notify_publishing_results(results)
        self._refresh_recent_publications()

    def _on_publish_error(self, _message: str) -> None:
        """Clear retry state after an unexpected publishing error."""
        if self._get_wordpress_tag_preparation().is_shutting_down:
            return

        self._last_publish_request = None
        self._last_publish_results = ()

        self._retry_failed_button.setEnabled(False)
        self._publish_status.show_error()

        self.notify(
            NotificationSeverity.ERROR,
            "Publishing interrupted",
            "Publishing could not be completed. "
            "Check the destination accounts before retrying.",
        )

    def _on_publishing_finished(self) -> None:
        """Restore publishing controls after thread cleanup."""
        if self._get_wordpress_tag_preparation().is_shutting_down:
            return

        self._set_publishing_busy(False)

    def shutdown(self) -> None:
        """Stop the background publishing controller."""
        self._publishing_controller.shutdown()
