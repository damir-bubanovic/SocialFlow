"""Coordinate account connection verification and active request state."""
from collections.abc import Callable

from PySide6.QtWidgets import QPushButton
from socialflow.application.notifications.notification import Notification
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus

from .verification_context import ActiveVerificationContext
from .verification_controller import VerificationController
from .verification_credentials import VerificationCredentialValidator
from .verification_feedback import VerificationFeedbackPresenter


class VerificationCoordinator:
    """Own verification state; AccountsPage retains Qt signal receivers."""

    def __init__(
        self, *, account_list: AccountList, account_status: AccountStatus,
        list_accounts: ListAccounts, verify_button: QPushButton,
        wordpress_controller: Callable[[], VerificationController | None],
        facebook_controller: Callable[[], VerificationController | None],
        instagram_controller: Callable[[], VerificationController | None],
        notify: Callable[[Notification], None], finished: Callable[[], None],
        update_buttons: Callable[[], None], page_is_running: Callable[[], bool],
        credential_revision_provider: (
            Callable[[str], int | None] | None
        ) = None,
    ) -> None:
        self.account_list = account_list
        self.account_status = account_status
        self._list_accounts = list_accounts
        self.verify_button = verify_button
        self._wordpress_controller = wordpress_controller
        self._facebook_controller = facebook_controller
        self._instagram_controller = instagram_controller
        self._notify = notify
        self._finished = finished
        self._update_buttons = update_buttons
        self._page_is_running = page_is_running
        self._credential_revision_provider = credential_revision_provider
        self._active_context = ActiveVerificationContext()

        self._credential_validator = VerificationCredentialValidator(
            revision_provider=lambda: self._credential_revision_provider,
        )

        self._feedback_presenter = VerificationFeedbackPresenter(
            account_status=self.account_status,
            notify=lambda notification: self._notify(notification),
            account_exists=lambda destination: (
                self.active_verification_account_exists(destination)
            ),
            credential_revision_matches=lambda: (
                self._active_credential_revision_matches()
            ),
            account_is_selected=lambda: (
                self.active_verification_account_is_selected()
            ),
            account_list=self.account_list,
            credential_key=lambda account: self._credential_key(account),
            read_credential_revision=lambda key: (
                self._read_credential_revision(key)
            ),
            credential_tracking_enabled=lambda: (
                self._credential_revision_provider is not None
            ),
            active_credential_context=lambda: (
                self._active_context.credential_context()
            ),
        )

    @property
    def active_verification_account_id(self):
        return self._active_context.account_id

    @active_verification_account_id.setter
    def active_verification_account_id(self, value) -> None:
        self._active_context.account_id = value

    @property
    def active_verification_destination(self) -> PublishingDestination | None:
        return self._active_context.destination

    @active_verification_destination.setter
    def active_verification_destination(self, value: PublishingDestination | None) -> None:
        self._active_context.destination = value

    @property
    def active_verification_account(self) -> Account | None:
        return self._active_context.account

    @active_verification_account.setter
    def active_verification_account(self, value: Account | None) -> None:
        self._active_context.account = value

    @property
    def _active_credential_key(self) -> str | None:
        return self._active_context.credential_key

    @property
    def _active_credential_revision(self) -> int | None:
        return self._active_context.credential_revision

    @property
    def _verification_controller(self):
        return self._wordpress_controller()

    @property
    def _facebook_verification_controller(self):
        return self._facebook_controller()

    @property
    def _instagram_verification_controller(self):
        return self._instagram_controller()

    def notify_wordpress_verification_error(
        self,
        _message: str,
    ) -> None:
        """Publish a safe notification for a WordPress verification error."""
        self._notify_verification_error(
            PublishingDestination.WORDPRESS,
            "WordPress",
        )

    def notify_wordpress_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a WordPress verification outcome."""
        self._notify_verification_result(
            PublishingDestination.WORDPRESS,
            "WordPress",
            result,
        )

    def notify_facebook_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a Facebook verification result."""
        self._notify_verification_result(
            PublishingDestination.FACEBOOK,
            "Facebook",
            result,
        )

    def notify_facebook_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        self._notify_verification_error(
            PublishingDestination.FACEBOOK,
            "Facebook",
        )

    def notify_instagram_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish an Instagram verification result."""
        self._notify_verification_result(
            PublishingDestination.INSTAGRAM,
            "Instagram",
            result,
        )

    def notify_instagram_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        self._notify_verification_error(
            PublishingDestination.INSTAGRAM,
            "Instagram",
        )

    # noinspection PyUnusedLocal
    def handle_credential_revision_changed(
        self,
        key: str,
        revision: int,
    ) -> None:
        """Reconcile displayed feedback after a credential mutation."""
        self._feedback_presenter.credential_revision_changed(key, revision)

    def reconcile_displayed_verification_selection(self) -> None:
        """Invalidate verification feedback for an unselected account."""
        self._feedback_presenter.reconcile_selection()

    def _present_verification_feedback(
        self,
        present: Callable[[ConnectionResult | str], None],
        feedback: ConnectionResult | str,
    ) -> None:
        """Present feedback and bind its original credential context."""
        self._feedback_presenter.present_feedback(present, feedback)

    @staticmethod
    def _credential_key(account: Account) -> str | None:
        """Resolve the credential key for a supported account."""
        return VerificationCredentialValidator.credential_key(account)

    def _read_credential_revision(self, key: str) -> int | None:
        """Read a stable revision without exposing provider failures."""
        return self._credential_validator.read_revision(key)

    def _active_credential_revision_matches(self) -> bool:
        """Confirm that the original credential has not been mutated."""
        return self._credential_validator.revision_matches(
            active_context=lambda: (
                self._active_context.credential_context()
            ),
            read_revision=lambda key: (
                self._read_credential_revision(key)
            ),
        )

    def active_verification_account_exists(
            self,
            destination: PublishingDestination | None = None,
    ) -> bool:
        """Validate the original verification account and configuration."""
        account_id = self._active_context.account_id
        original_destination = self._active_context.destination
        original_account = self._active_context.account

        if (
                account_id is None
                or original_destination is None
                or original_account is None
        ):
            return False

        if (
                destination is not None
                and destination != original_destination
        ):
            return False

        try:
            accounts = self._list_accounts.execute()
        except (AccountStorageError, OSError):
            # Fail closed when persisted account identity or
            # configuration cannot be reliably confirmed.
            return False

        account_exists = any(
            account.id == account_id
            and account.destination == original_destination
            and account.wordpress_config
            == original_account.wordpress_config
            and account.facebook_config
            == original_account.facebook_config
            and account.instagram_config
            == original_account.instagram_config
            for account in accounts
        )

        return (
            account_exists
            and self._active_credential_revision_matches()
        )

    def active_verification_account_is_selected(self) -> bool:
        """Check whether the original verification account is selected."""
        account_id = self._active_context.account_id
        destination = self._active_context.destination

        if account_id is None or destination is None:
            return False

        # A current item is not necessarily a selected item.
        selected_items = self.account_list.selectedItems()

        if (
            not selected_items
            or self.account_list.currentItem() not in selected_items
        ):
            return False

        selected_account = self.account_list.selected_account()

        if selected_account is None:
            return False

        return (
            selected_account.id == account_id
            and selected_account.destination == destination
        )

    def handle_wordpress_verification_finished(self) -> None:
        """Complete verification originating from WordPress."""
        self.handle_verification_finished(
            PublishingDestination.WORDPRESS
        )

    def handle_facebook_verification_finished(self) -> None:
        """Complete verification originating from Facebook."""
        self.handle_verification_finished(
            PublishingDestination.FACEBOOK
        )

    def handle_instagram_verification_finished(self) -> None:
        """Complete verification originating from Instagram."""
        self.handle_verification_finished(
            PublishingDestination.INSTAGRAM
        )

    def handle_verification_finished(
            self,
            destination: PublishingDestination,
    ) -> None:
        """Clear context only for the originating verification provider."""
        if not self._active_context.finish(destination):
            return

        self._update_buttons()
        self._finished()

    def _controller_for_destination(
        self,
        destination: PublishingDestination,
    ) -> VerificationController | None:
        """Resolve the current controller for a publishing destination."""
        if destination == PublishingDestination.WORDPRESS:
            return self._verification_controller
        if destination == PublishingDestination.FACEBOOK:
            return self._facebook_verification_controller
        if destination == PublishingDestination.INSTAGRAM:
            return self._instagram_verification_controller
        return None

    def can_verify(
        self,
        destination: PublishingDestination,
    ) -> bool:
        """Report whether a verification controller is available."""
        return self._controller_for_destination(destination) is not None

    def handle_verify_connection(self) -> None:
        """Start verification of the selected publishing account."""
        account = self.account_list.selected_account()
        if account is None:
            return

        controller = self._controller_for_destination(
            account.destination,
        )

        if controller is None or self._page_is_running():
            return

        credential_key = None
        credential_revision = None

        if self._credential_revision_provider is not None:
            credential_key = self._credential_key(account)

            if credential_key is None:
                return

            credential_revision = self._read_credential_revision(
                credential_key,
            )

            if credential_revision is None:
                self.account_status.show_info(
                    "Credential verification is temporarily unavailable."
                )
                return

        self.verify_button.setEnabled(False)

        self._active_context.begin(
            account,
            credential_key,
            credential_revision,
        )

        controller.start(account)

    @property
    def verification_is_running(self) -> bool:
        """Report whether any connection verification is active."""
        wordpress_running = (
                self._verification_controller is not None
                and self._verification_controller.is_running
        )
        facebook_running = (
                self._facebook_verification_controller is not None
                and self._facebook_verification_controller.is_running
        )
        instagram_running = (
                self._instagram_verification_controller is not None
                and self._instagram_verification_controller.is_running
        )

        return wordpress_running or facebook_running or instagram_running

    def _notify_verification_result(
        self,
        destination: PublishingDestination,
        provider_name: str,
        result: ConnectionResult,
    ) -> None:
        """Present an accepted verification result."""
        self._feedback_presenter.present_result(
            destination, provider_name, result,
        )

    def _notify_verification_error(
        self,
        destination: PublishingDestination,
        provider_name: str,
    ) -> None:
        """Present an accepted verification error."""
        self._feedback_presenter.present_error(
            destination, provider_name,
        )
