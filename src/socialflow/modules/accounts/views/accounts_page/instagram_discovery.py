"""Coordinate Instagram account discovery for the accounts view."""

from collections.abc import Callable

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.controllers.instagram_account_discovery_controller import (
    InstagramAccountDiscoveryController,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)


class InstagramDiscoveryCoordinator:
    """Own Instagram discovery request state and feedback."""

    def __init__(
        self,
        *,
        account_list: AccountList,
        account_form: AccountForm,
        account_status: AccountStatus,
        controller: InstagramAccountDiscoveryController | None,
        notify: Callable[[Notification], None],
    ) -> None:
        self.account_list = account_list
        self.account_form = account_form
        self.account_status = account_status

        self._controller = controller
        self._notify = notify

        self._context: tuple | None = None
        self._status_generation: int | None = None

    def current_discovery_context(self) -> tuple:
        """Identify the account, platform and discovery generation."""
        account = self.account_list.selected_account()

        return (
            account.id if account is not None else None,
            self.account_form.selected_destination(),
            self.account_form.instagram_discovery_generation,
        )

    def _context_is_current(self) -> bool:
        """Return whether results still belong to the active form."""
        return (
            self._context is not None
            and self._context == self.current_discovery_context()
            and self.account_form.selected_destination()
            == PublishingDestination.INSTAGRAM
        )

    def invalidate_discovery(self) -> None:
        """Discard results belonging to an earlier form context."""
        self._context = None
        self._status_generation = None

        self.account_form.clear_discovered_instagram_accounts()

        self.account_form.set_instagram_discovery_running(
            self._controller is not None
            and self._controller.is_running
        )

    def handle_discovery_requested(
        self,
        user_access_token: str,
    ) -> None:
        """Start Instagram discovery outside the UI thread."""
        controller = self._controller

        if (
            self.account_form.selected_destination()
            != PublishingDestination.INSTAGRAM
        ):
            self.invalidate_discovery()
            return

        if controller is None:
            self.account_form.set_instagram_discovery_running(False)

            message = (
                "Instagram account discovery is not configured."
            )

            self.account_status.show_connection_error(message)

            self._notify(
                Notification(
                    severity=NotificationSeverity.ERROR,
                    title="Instagram account discovery failed",
                    message=message,
                    source="accounts",
                )
            )
            return

        if controller.is_running:
            self.account_form.set_instagram_discovery_running(True)
            return

        if (
            not isinstance(user_access_token, str)
            or not user_access_token.strip()
        ):
            self.account_form.set_instagram_discovery_running(False)
            return

        self._context = self.current_discovery_context()

        self._status_generation = (
            self.account_status.presentation_generation
        )

        self.account_form.set_instagram_discovery_running(True)

        controller.start(user_access_token.strip())

        self._notify(
            Notification(
                severity=NotificationSeverity.PROGRESS,
                title="Instagram account discovery",
                message="Retrieving linked Instagram accounts...",
                source="accounts",
            )
        )

    def _present_outcome(
        self,
        severity: NotificationSeverity,
        title: str,
        message: str,
    ) -> None:
        """Present feedback without replacing a newer inline status."""
        if (
            self._status_generation
            == self.account_status.presentation_generation
        ):
            self.account_status.show_notification(
                severity,
                message,
            )

        self._notify(
            Notification(
                severity=severity,
                title=title,
                message=message,
                source="accounts",
            )
        )

    def handle_accounts_discovered(
        self,
        accounts: list[DiscoveredInstagramAccount],
    ) -> None:
        """Display results only for the originating form context."""
        if not self._context_is_current():
            return

        self.account_form.set_discovered_instagram_accounts(
            accounts
        )

        account_count = len(accounts)

        if account_count == 0:
            self._present_outcome(
                NotificationSeverity.WARNING,
                "No Instagram accounts found",
                (
                    "No linked Instagram accounts were found. "
                    "Check your Facebook Page links and permissions."
                ),
            )
            return

        self._present_outcome(
            NotificationSeverity.SUCCESS,
            "Instagram account discovery complete",
            (
                f"Found {account_count} Instagram "
                f"{'account' if account_count == 1 else 'accounts'}."
            ),
        )

    def handle_discovery_error(
        self,
        _message: str,
    ) -> None:
        """Report a sanitized error for the originating request."""
        if not self._context_is_current():
            return

        self._present_outcome(
            NotificationSeverity.ERROR,
            "Instagram account discovery failed",
            (
                "Instagram accounts could not be retrieved. "
                "Check your Meta User Access Token and permissions, "
                "then try again."
            ),
        )

    def handle_discovery_finished(self) -> None:
        """Clear request context and restore discovery controls."""
        self._context = None
        self._status_generation = None

        self.account_form.set_instagram_discovery_running(False)