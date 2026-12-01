"""Coordinate account connection verification and active request state."""
from collections.abc import Callable

from PySide6.QtWidgets import QPushButton
from socialflow.application.notifications.notification import Notification, NotificationSeverity
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.modules.accounts.controllers.wordpress_verification_controller import WordPressVerificationController
from socialflow.modules.accounts.controllers.facebook_verification_controller import FacebookVerificationController
from socialflow.modules.accounts.controllers.instagram_verification_controller import InstagramVerificationController


class VerificationCoordinator:
    """Own verification state; AccountsPage retains Qt signal receivers."""

    def __init__(
        self, *, account_list: AccountList, account_status: AccountStatus,
        list_accounts: ListAccounts, verify_button: QPushButton,
        wordpress_controller: Callable[[], WordPressVerificationController | None],
        facebook_controller: Callable[[], FacebookVerificationController | None],
        instagram_controller: Callable[[], InstagramVerificationController | None],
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
        self._active_credential_key: str | None = None
        self._active_credential_revision: int | None = None
        # Preserve the original account identity, destination,
        # and connection configuration throughout verification.
        self._active_verification_account_id = None
        self._active_verification_destination: (
                PublishingDestination | None
        ) = None
        self._active_verification_account: Account | None = None

    @property
    def active_verification_account_id(self):
        return self._active_verification_account_id

    @active_verification_account_id.setter
    def active_verification_account_id(self, value) -> None:
        self._active_verification_account_id = value

    @property
    def active_verification_destination(self) -> PublishingDestination | None:
        return self._active_verification_destination

    @active_verification_destination.setter
    def active_verification_destination(self, value: PublishingDestination | None) -> None:
        self._active_verification_destination = value

    @property
    def active_verification_account(self) -> Account | None:
        return self._active_verification_account

    @active_verification_account.setter
    def active_verification_account(self, value: Account | None) -> None:
        self._active_verification_account = value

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
        if not self.active_verification_account_exists(
                PublishingDestination.WORDPRESS
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_error,
                "An unexpected error occurred while verifying "
                "the WordPress account connection."
            )

        self._notify(
            Notification(
                severity=NotificationSeverity.ERROR,
                title="WordPress verification error",
                message=(
                    "An unexpected error occurred while verifying "
                    "the WordPress account connection."
                ),
                source="accounts",
            )
        )

    def notify_wordpress_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a WordPress verification outcome."""
        if not self.active_verification_account_exists(
                PublishingDestination.WORDPRESS
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        connected = result.is_connected

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_result,
                ConnectionResult(
                    status=result.status,
                    message=(
                        "The WordPress account connection is working."
                        if connected
                        else (
                            "The WordPress account connection "
                            "could not be verified."
                        )
                    ),
                )
            )

        self._notify(
            Notification(
                severity=(
                    NotificationSeverity.SUCCESS
                    if connected
                    else NotificationSeverity.ERROR
                ),
                title=(
                    "WordPress connection verified"
                    if connected
                    else "WordPress verification failed"
                ),
                message=(
                    "The WordPress account connection was successfully verified."
                    if connected
                    else "The WordPress account connection could not be verified."
                ),
                source="accounts",
            )
        )

    def notify_facebook_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a Facebook verification result."""
        if not self.active_verification_account_exists(
                PublishingDestination.FACEBOOK
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        connected = result.is_connected

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_result,
                ConnectionResult(
                    status=result.status,
                    message=(
                        "The Facebook account connection is working."
                        if connected
                        else (
                            "The Facebook account connection "
                            "could not be verified."
                        )
                    ),
                )
            )

        self._notify(
            Notification(
                severity=(
                    NotificationSeverity.SUCCESS
                    if connected
                    else NotificationSeverity.ERROR
                ),
                title=(
                    "Facebook connection verified"
                    if connected
                    else "Facebook verification failed"
                ),
                message=(
                    "The Facebook account connection was successfully verified."
                    if connected
                    else "The Facebook account connection could not be verified."
                ),
                source="accounts",
            )
        )

    def notify_facebook_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        if not self.active_verification_account_exists(
                PublishingDestination.FACEBOOK
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_error,
                "An unexpected error occurred while verifying "
                "the Facebook account connection."
            )

        self._notify(
            Notification(
                severity=NotificationSeverity.ERROR,
                title="Facebook verification error",
                message=(
                    "An unexpected error occurred while verifying "
                    "the Facebook account connection."
                ),
                source="accounts",
            )
        )

    def notify_instagram_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish an Instagram verification result."""
        if not self.active_verification_account_exists(
                PublishingDestination.INSTAGRAM
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        connected = result.is_connected

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_result,
                ConnectionResult(
                    status=result.status,
                    message=(
                        "The Instagram account connection is working."
                        if connected
                        else (
                            "The Instagram account connection "
                            "could not be verified."
                        )
                    ),
                )
            )

        self._notify(
            Notification(
                severity=(
                    NotificationSeverity.SUCCESS
                    if connected
                    else NotificationSeverity.ERROR
                ),
                title=(
                    "Instagram connection verified"
                    if connected
                    else "Instagram verification failed"
                ),
                message=(
                    "The Instagram account connection was successfully verified."
                    if connected
                    else "The Instagram account connection could not be verified."
                ),
                source="accounts",
            )
        )

    def notify_instagram_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        if not self.active_verification_account_exists(
                PublishingDestination.INSTAGRAM
        ):
            return

        # Revalidate the credential at outcome acceptance.
        if not self._active_credential_revision_matches():
            return

        if (
            self.active_verification_account_is_selected()
            and self._active_credential_revision_matches()
        ):
            self._present_verification_feedback(
                self.account_status.show_connection_error,
                "An unexpected error occurred while verifying "
                "the Instagram account connection."
            )

        self._notify(
            Notification(
                severity=NotificationSeverity.ERROR,
                title="Instagram verification error",
                message=(
                    "An unexpected error occurred while verifying "
                    "the Instagram account connection."
                ),
                source="accounts",
            )
        )

    # noinspection PyUnusedLocal
    def handle_credential_revision_changed(
        self,
        key: str,
        revision: int,
    ) -> None:
        """Reconcile displayed feedback after a credential mutation."""
        context = self.account_status.verification_context

        if context is None:
            return

        if context.credential_key != key:
            return

        # Queued events may arrive late or out of order.
        # The authoritative revision determines validity.
        current_revision = self._read_credential_revision(key)

        if current_revision == context.credential_revision:
            return

        # Invalidate only the captured presentation. A newer
        # presentation may have replaced it during revision lookup.
        self.account_status.invalidate_verification_context(
            context.presentation_id,
        )

    def reconcile_displayed_verification_selection(self) -> None:
        """Invalidate verification feedback for an unselected account."""
        context = self.account_status.verification_context

        if context is None:
            return

        selected_items = self.account_list.selectedItems()

        if selected_items:
            account = self.account_list.selected_account()

            if (
                account is not None
                and self.account_list.currentItem() in selected_items
                and self._credential_key(account)
                == context.credential_key
            ):
                return

        self.account_status.invalidate_verification_context(
            context.presentation_id,
        )

    def _present_verification_feedback(
        self,
        present: Callable[[ConnectionResult | str], None],
        feedback: ConnectionResult | str,
    ) -> None:
        """Present feedback and bind its original credential context."""
        credential_key = self._active_credential_key
        credential_revision = self._active_credential_revision

        expected_generation = (
            self.account_status.presentation_generation + 1
        )

        present(feedback)

        if (
            self._credential_revision_provider is None
            or credential_key is None
            or credential_revision is None
        ):
            return

        presentation_id = (
            self.account_status.bind_verification_context(
                credential_key,
                credential_revision,
                expected_generation=expected_generation,
            )
        )

        if presentation_id is None:
            # A newer presentation owns the displayed feedback.
            return

        # Selection may have changed while the widget was
        # presenting feedback, before ownership was bound.
        self.reconcile_displayed_verification_selection()

        # Reconcile the displayed feedback with the original
        # credential revision after the widget callback returns.
        if (
            self._read_credential_revision(credential_key)
            != credential_revision
        ):
            self.account_status.invalidate_verification_context(
                presentation_id,
            )

    @staticmethod
    def _credential_key(account: Account) -> str | None:
        """Resolve the credential key for a supported account."""
        if account.destination == PublishingDestination.WORDPRESS:
            return WordPressCredentialKeys.application_password(account)

        if account.destination == PublishingDestination.FACEBOOK:
            return FacebookCredentialKeys.page_access_token(account)

        if account.destination == PublishingDestination.INSTAGRAM:
            config = account.instagram_config

            if config is None or not config.is_complete():
                return None

            return InstagramCredentialKeys.identity_bound_access_token(
                account
            )

        return None

    def _read_credential_revision(self, key: str) -> int | None:
        """Read a stable revision without exposing provider failures."""
        provider = self._credential_revision_provider

        if provider is None:
            return None

        # noinspection PyBroadException
        try:
            revision = provider(key)
        except Exception:
            # Fail closed without exposing potentially sensitive details.
            return None

        if type(revision) is not int or revision < 0:
            return None

        return revision

    def _active_credential_revision_matches(self) -> bool:
        """Confirm that the original credential has not been mutated."""
        if self._credential_revision_provider is None:
            return True

        key = self._active_credential_key
        original_revision = self._active_credential_revision

        if key is None or original_revision is None:
            return False

        return (
            self._read_credential_revision(key)
            == original_revision
        )

    def active_verification_account_exists(
            self,
            destination: PublishingDestination | None = None,
    ) -> bool:
        """Validate the original verification account and configuration."""
        account_id = self._active_verification_account_id
        original_destination = self._active_verification_destination
        original_account = self._active_verification_account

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
        account_id = self._active_verification_account_id
        destination = self._active_verification_destination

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
        if self._active_verification_account_id is None:
            return

        if self._active_verification_destination != destination:
            return

        self._active_verification_account_id = None
        self._active_verification_destination = None
        self._active_verification_account = None
        self._active_credential_key = None
        self._active_credential_revision = None
        self._update_buttons()
        self._finished()

    def handle_verify_connection(self) -> None:
        """Start verification of the selected publishing account."""
        account = self.account_list.selected_account()
        if account is None:
            return

        if account.destination == PublishingDestination.WORDPRESS:
            controller = self._verification_controller
        elif account.destination == PublishingDestination.FACEBOOK:
            controller = self._facebook_verification_controller
        elif account.destination == PublishingDestination.INSTAGRAM:
            controller = self._instagram_verification_controller
        else:
            return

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

        self._active_credential_key = credential_key
        self._active_credential_revision = credential_revision

        # Keep the original account identity, destination,
        # and connection configuration throughout verification.
        self._active_verification_account_id = account.id
        self._active_verification_destination = account.destination
        self._active_verification_account = account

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