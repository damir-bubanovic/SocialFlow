"""Coordinate Facebook Page discovery for the accounts view."""
from collections.abc import Callable

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.controllers.facebook_page_discovery_controller import (
    FacebookPageDiscoveryController,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus


class FacebookDiscoveryCoordinator:
    """Own discovery request state while AccountsPage retains Qt ownership."""

    def __init__(
        self,
        *,
        account_list: AccountList,
        account_form: AccountForm,
        account_status: AccountStatus,
        controller: FacebookPageDiscoveryController | None,
        notify: Callable[[Notification], None],
    ) -> None:
        self.account_list = account_list
        self.account_form = account_form
        self.account_status = account_status
        self._facebook_discovery_controller = controller
        self._notify = notify
        self._facebook_discovery_context: tuple | None = None
        self._facebook_discovery_generation = 0

    @property
    def discovery_context(self) -> tuple | None:
        """Return the active discovery request context."""
        return self._facebook_discovery_context

    @discovery_context.setter
    def discovery_context(self, value: tuple | None) -> None:
        self._facebook_discovery_context = value

    @property
    def discovery_generation(self) -> int:
        """Return the current discovery generation."""
        return self._facebook_discovery_generation

    @discovery_generation.setter
    def discovery_generation(self, value: int) -> None:
        self._facebook_discovery_generation = value

    def current_discovery_context(self) -> tuple:
        """Identify the account and form context for discovery."""
        account = self.account_list.selected_account()

        return (
            account.id if account is not None else None,
            self.account_form.selected_destination(),
            self._facebook_discovery_generation,
        )

    def invalidate_discovery(self, *_args) -> None:
        """Invalidate results from an earlier form context."""
        self._facebook_discovery_generation += 1
        self._facebook_discovery_context = None
        self.account_form.clear_discovered_facebook_pages()

        controller = self._facebook_discovery_controller
        if controller is not None and controller.is_running:
            self.account_form.set_facebook_discovery_running(True)

    def handle_discovery_requested(
        self,
        user_access_token: str,
    ) -> None:
        """Start Facebook Page discovery outside the UI thread."""
        controller = self._facebook_discovery_controller

        if controller is None:
            self.account_form.set_facebook_discovery_running(False)
            self.account_status.show_error()
            return

        if controller.is_running:
            self.account_form.set_facebook_discovery_running(True)
            return

        self._facebook_discovery_context = (
            self.current_discovery_context()
        )

        controller.start(user_access_token)

        self._notify(
            Notification(
                severity=NotificationSeverity.PROGRESS,
                title="Facebook Page discovery",
                message="Retrieving Facebook Pages...",
                source="accounts",
            )
        )

    def handle_pages_discovered(self, pages: list) -> None:
        """Display Pages only for the originating form context."""
        if self._facebook_discovery_context is None:
            return

        if (
                self._facebook_discovery_context
                != self.current_discovery_context()
        ):
            return

        if (
                self.account_form.selected_destination()
                != PublishingDestination.FACEBOOK
        ):
            return

        self.account_form.set_discovered_facebook_pages(pages)

        page_count = len(pages)

        self._notify(
            Notification(
                severity=NotificationSeverity.SUCCESS,
                title="Facebook Page discovery complete",
                message=(
                    f"Found {page_count} Facebook "
                    f"{'Page' if page_count == 1 else 'Pages'}."
                ),
                source="accounts",
            )
        )

    def handle_discovery_error(self, _message: str) -> None:
        """Report credential-safe errors for the originating form context."""
        if self._facebook_discovery_context is None:
            return

        if (
                self._facebook_discovery_context
                != self.current_discovery_context()
        ):
            return

        safe_message = (
            "Facebook Pages could not be retrieved. "
            "Check your access token and permissions, then try again."
        )

        self.account_status.show_connection_error(safe_message)

        self._notify(
            Notification(
                severity=NotificationSeverity.ERROR,
                title="Facebook Page discovery failed",
                message=safe_message,
                source="accounts",
            )
        )

    def handle_discovery_finished(self) -> None:
        """Clear request context and restore discovery controls."""
        self._facebook_discovery_context = None
        self.account_form.set_facebook_discovery_running(False)
