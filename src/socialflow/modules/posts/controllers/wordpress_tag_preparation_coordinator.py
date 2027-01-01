from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QDialog, QPushButton, QWidget

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.components.publish_status import PublishStatus
from socialflow.modules.posts.components.wordpress_tag_confirmation_dialog import (
    WordPressTagConfirmationDialog,
)
from socialflow.modules.posts.controllers.wordpress_tag_creation_controller import (
    WordPressTagCreationController,
)
from socialflow.modules.posts.controllers.wordpress_tag_preparation_controller import (
    WordPressTagPreparationController,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.models.remote_tag_creation_plan import (
    RemoteTagCreationPlan,
)


class WordPressTagPreparationCoordinator(QObject):
    """Coordinate approved WordPress tag preparation before publishing."""

    def __init__(
        self,
        *,
        wordpress_tag_preparation_controller: (
            WordPressTagPreparationController | None
        ),
        wordpress_tag_creation_controller: (
            WordPressTagCreationController | None
        ),
        publish_status: PublishStatus,
        retry_failed_button: QPushButton,
        set_publishing_busy: Callable[[bool], None],
        publishing_workflow_is_busy: Callable[[], bool],
        start_publishing: Callable[[PublishRequest], None],
        build_failed_retry_request: Callable[[], PublishRequest | None],
        notify: Callable[[NotificationSeverity, str, str], None],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)

        self._dialog_parent = parent
        self._publish_status = publish_status
        self._retry_failed_button = retry_failed_button
        self._set_publishing_busy = set_publishing_busy
        self._publishing_workflow_is_busy = publishing_workflow_is_busy
        self._start_publishing = start_publishing
        self._build_failed_retry_request = build_failed_retry_request
        self._notify = notify

        self._wordpress_tag_preparation_controller = (
            wordpress_tag_preparation_controller
        )
        self._wordpress_tag_creation_controller = (
            wordpress_tag_creation_controller
        )
        if self._wordpress_tag_creation_controller is not None:
            self._wordpress_tag_creation_controller.setParent(self)
        if self._wordpress_tag_creation_controller is not None:
            self._wordpress_tag_creation_controller.tags_created.connect(
                self._on_wordpress_tags_created
            )
            self._wordpress_tag_creation_controller.error_occurred.connect(
                self._on_wordpress_tag_creation_error
            )
            self._wordpress_tag_creation_controller.finished.connect(
                self._on_wordpress_tag_creation_finished
            )
        if self._wordpress_tag_preparation_controller is not None:
            self._wordpress_tag_preparation_controller.setParent(self)
        self._pending_publish_request: PublishRequest | None = None
        self._pending_wordpress_accounts: list[Account] = []
        self._preparing_wordpress_account: Account | None = None
        self._wordpress_preparation_shutting_down = False
        self._approved_wordpress_tag_plans: dict[
            object,
            RemoteTagCreationPlan,
        ] = {}
        self._wordpress_tag_creation_failed = False
        self._wordpress_tag_creation_completed = False
        if self._wordpress_tag_preparation_controller is not None:
            self._wordpress_tag_preparation_controller.plan_ready.connect(
                self._on_wordpress_tag_plan_ready
            )
            self._wordpress_tag_preparation_controller.error_occurred.connect(
                self._on_wordpress_tag_preparation_error
            )
            self._wordpress_tag_preparation_controller.finished.connect(
                self._on_wordpress_tag_preparation_finished
            )

    @property
    def is_shutting_down(self) -> bool:
        """Return whether preparation shutdown has begun."""
        return self._wordpress_preparation_shutting_down

    @property
    def has_pending_request(self) -> bool:
        """Return whether a publication is awaiting tag preparation."""
        return self._pending_publish_request is not None

    @property
    def is_preparing(self) -> bool:
        """Return whether the preparation worker is running."""
        controller = self._wordpress_tag_preparation_controller
        return controller is not None and controller.is_running

    @property
    def is_creating(self) -> bool:
        """Return whether the approved creation worker is running."""
        controller = self._wordpress_tag_creation_controller
        return controller is not None and controller.is_running

    def begin(
            self,
            request: PublishRequest,
    ) -> None:
        """Check selected WordPress accounts before publishing."""
        if self._publishing_workflow_is_busy():
            return

        controller = self._wordpress_tag_preparation_controller

        wordpress_accounts = [
            account
            for account in request.accounts
            if account.destination == PublishingDestination.WORDPRESS
        ]

        if not wordpress_accounts or not request.post.tags:
            self._start_publishing(request)
            return

        if controller is None:
            self._publish_status.set_text(
                "WordPress tag preparation is unavailable.",
                severity=NotificationSeverity.ERROR,
            )
            self._notify(
                NotificationSeverity.ERROR,
                "Publishing preparation failed",
                "WordPress tag preparation is unavailable.",
            )
            return

        self._pending_publish_request = request
        self._pending_wordpress_accounts = wordpress_accounts

        self._set_publishing_busy(True)
        self._retry_failed_button.setEnabled(False)

        self._publish_status.set_text(
            "Checking WordPress tags before publishing..."
        )

        self._start_next_wordpress_tag_preparation()

    def _start_next_wordpress_tag_preparation(self) -> None:
        """Prepare tags for the next selected WordPress account."""
        controller = self._wordpress_tag_preparation_controller

        if (
                controller is None
                or self._wordpress_preparation_shutting_down
                or controller.is_running
                or self._pending_publish_request is None
        ):
            return

        if not self._pending_wordpress_accounts:
            return

        account = self._pending_wordpress_accounts.pop(0)
        self._preparing_wordpress_account = account

        controller.start(
            account=account,
            selected_tags=self._pending_publish_request.post.tags,
        )

    def _on_wordpress_tag_plan_ready(
            self,
            plan: RemoteTagCreationPlan,
    ) -> None:
        """Request confirmation for missing WordPress tags."""
        if (
                self._wordpress_preparation_shutting_down
                or self._pending_publish_request is None
        ):
            return

        if not plan.requires_confirmation:
            return

        account = self._preparing_wordpress_account

        if account is None:
            self._cancel_wordpress_tag_preparation()
            return

        dialog = WordPressTagConfirmationDialog(
            plan=plan,
            parent=self._dialog_parent,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._publish_status.set_text(
                "Publishing cancelled. WordPress tags were not approved.",
                severity=NotificationSeverity.WARNING,
            )
            self._cancel_wordpress_tag_preparation()
            return

        if self._wordpress_tag_creation_controller is None:
            self._publish_status.set_text(
                "WordPress tag creation is unavailable.",
                severity=NotificationSeverity.ERROR,
            )
            self._cancel_wordpress_tag_preparation()
            self._notify(
                NotificationSeverity.ERROR,
                "Publishing preparation failed",
                "WordPress tag creation is unavailable.",
            )
            return

        self._approved_wordpress_tag_plans[account.id] = plan

        self._publish_status.set_text(
            f"WordPress tag creation approved for {account.name}."
        )

    def _on_wordpress_tag_preparation_error(self, _message: str) -> None:
        """Cancel publishing when tag preparation fails."""
        if self._wordpress_preparation_shutting_down:
            return

        self._publish_status.set_text(
            "WordPress tags could not be prepared.",
            severity=NotificationSeverity.ERROR,
        )
        self._cancel_wordpress_tag_preparation()
        self._notify(
            NotificationSeverity.ERROR,
            "Publishing preparation failed",
            "WordPress tags could not be prepared.",
        )

    def _on_wordpress_tag_preparation_finished(self) -> None:
        """Start approved creation or continue checking accounts."""
        if self._wordpress_preparation_shutting_down:
            return

        account = self._preparing_wordpress_account
        self._preparing_wordpress_account = None

        if self._pending_publish_request is None:
            return

        if account is not None:
            plan = self._approved_wordpress_tag_plans.pop(
                account.id,
                None,
            )

            if plan is not None:
                controller = self._wordpress_tag_creation_controller

                if controller is None:
                    self._cancel_wordpress_tag_preparation()
                    self._notify(
                        NotificationSeverity.ERROR,
                        "Publishing preparation failed",
                        "WordPress tag creation is unavailable.",
                    )
                    return

                self._preparing_wordpress_account = account
                self._wordpress_tag_creation_failed = False
                self._wordpress_tag_creation_completed = False

                self._publish_status.set_text(
                    f"Creating approved WordPress tags for {account.name}..."
                )

                controller.start(
                    account=account,
                    plan=plan,
                )
                return

        self._continue_wordpress_tag_preparation()

    def _continue_wordpress_tag_preparation(self) -> None:
        """Check remaining accounts or begin publishing."""
        if (
                self._wordpress_preparation_shutting_down
                or self._pending_publish_request is None
        ):
            return

        if self._pending_wordpress_accounts:
            self._start_next_wordpress_tag_preparation()
            return

        request = self._pending_publish_request

        self._pending_publish_request = None
        self._pending_wordpress_accounts.clear()
        self._approved_wordpress_tag_plans.clear()

        self._start_publishing(request)

    def _on_wordpress_tags_created(self, _tags: object) -> None:
        """Record success only for an active tag-creation workflow."""
        if self._wordpress_preparation_shutting_down:
            return

        if (
                self._pending_publish_request is None
                or self._preparing_wordpress_account is None
        ):
            return

        self._wordpress_tag_creation_completed = True

    def _on_wordpress_tag_creation_error(self, _message: str) -> None:
        """Handle creation errors only for an active workflow."""
        if self._wordpress_preparation_shutting_down:
            return

        if (
                self._pending_publish_request is None
                or self._preparing_wordpress_account is None
        ):
            return

        self._wordpress_tag_creation_failed = True

        self._publish_status.set_text(
            "WordPress tags could not be created.",
            severity=NotificationSeverity.ERROR,
        )

        self._cancel_wordpress_tag_preparation()
        self._notify(
            NotificationSeverity.ERROR,
            "Publishing preparation failed",
            "WordPress tags could not be created.",
        )

    def _on_wordpress_tag_creation_finished(self) -> None:
        """Continue only after successful creation and thread cleanup."""
        if (
                self._wordpress_preparation_shutting_down
                or self._pending_publish_request is None
                or self._preparing_wordpress_account is None
        ):
            return

        succeeded = (
                self._wordpress_tag_creation_completed
                and not self._wordpress_tag_creation_failed
        )

        self._wordpress_tag_creation_completed = False
        self._wordpress_tag_creation_failed = False
        self._preparing_wordpress_account = None

        if not succeeded:
            self._cancel_wordpress_tag_preparation()
            return

        self._continue_wordpress_tag_preparation()

    def _cancel_wordpress_tag_preparation(self) -> None:
        """Discard the pending request and all approvals."""
        self._pending_publish_request = None
        self._pending_wordpress_accounts.clear()
        self._approved_wordpress_tag_plans.clear()

        self._preparing_wordpress_account = None
        self._wordpress_tag_creation_completed = False
        self._wordpress_tag_creation_failed = False

        self._set_publishing_busy(False)
        self._retry_failed_button.setEnabled(
            self._build_failed_retry_request() is not None
        )

    def prepare_shutdown(self) -> None:
        """Prevent queued work from restarting during shutdown."""
        self._wordpress_preparation_shutting_down = True
        self._pending_publish_request = None
        self._pending_wordpress_accounts.clear()

    def shutdown_preparation(self) -> None:
        """Stop the preparation controller."""
        controller = self._wordpress_tag_preparation_controller
        if controller is not None:
            controller.shutdown()

    def shutdown_creation(self) -> None:
        """Stop the approved tag creation controller."""
        controller = self._wordpress_tag_creation_controller
        if controller is not None:
            controller.shutdown()
