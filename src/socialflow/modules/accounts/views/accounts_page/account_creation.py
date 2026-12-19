"""Coordinate account creation and credential persistence."""

from collections.abc import Callable

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.errors import (
    AccountNotFoundError,
    DuplicateAccountError,
    InvalidAccountError,
)
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.save_wordpress_credentials import (
    SaveWordPressCredentials,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_status import AccountStatus


class AccountCreationCoordinator:
    """Coordinate account creation and provider credential outcomes."""

    def __init__(
        self,
        *,
        account_form: AccountForm,
        account_status: AccountStatus,
        refresh_accounts: Callable[[], None],
        accounts_changed: Callable[[], None],
        notify_outcome: Callable[[NotificationSeverity, str, str], None],
        add_account: Callable[[], AddAccount],
        remove_account: Callable[[], RemoveAccount],
        save_wordpress_credentials: Callable[
            [], SaveWordPressCredentials | None
        ],
        save_selected_facebook_page_token: Callable[[Account], None],
        save_facebook_user_access_token: Callable[[Account, str], bool],
        save_instagram_access_token: Callable[[Account, str], bool],
        save_instagram_user_access_token: Callable[[Account, str], bool],
    ) -> None:
        self.account_form = account_form
        self.account_status = account_status
        self._refresh_accounts = refresh_accounts
        self._accounts_changed = accounts_changed
        self._notify_outcome = notify_outcome
        self._resolve_add_account = add_account
        self._resolve_remove_account = remove_account
        self._resolve_save_wordpress_credentials = save_wordpress_credentials
        self.save_facebook_user_access_token = (
            save_facebook_user_access_token
        )
        self.save_selected_facebook_page_token = save_selected_facebook_page_token
        self.save_instagram_access_token = save_instagram_access_token
        self.save_instagram_user_access_token = (
            save_instagram_user_access_token
        )

    @property
    def _add_account(self) -> AddAccount:
        return self._resolve_add_account()

    @property
    def _remove_account(self) -> RemoveAccount:
        return self._resolve_remove_account()

    @property
    def _save_wordpress_credentials(self) -> SaveWordPressCredentials | None:
        return self._resolve_save_wordpress_credentials()

    def create(self) -> None:
        """Add an account and then save its WordPress credentials."""
        if self.account_form.selected_destination() is None:
            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                'Account creation failed',
                'The account creation did not complete successfully.',
            )
            return

        account = self.account_form.account()
        facebook_user_token = (
            self.account_form.facebook_user_access_token()
            if account.destination == PublishingDestination.FACEBOOK
            else ""
        )
        password = self.account_form.wordpress_application_password()

        instagram_user_token = (
            self.account_form.instagram_user_access_token_for_save()
            if account.destination == PublishingDestination.INSTAGRAM
            else ""
        )

        instagram_token = self.account_form.take_instagram_access_token()

        if (
                account.destination == PublishingDestination.INSTAGRAM
                and instagram_token.strip()
                and (
                account.instagram_config is None
                or not account.instagram_config.is_complete()
        )
        ):
            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                "Account creation failed",
                "A valid Instagram user ID is required.",
            )
            return

        try:
            self._add_account.execute(account)
        except (
            DuplicateAccountError,
            InvalidAccountError,
            AccountStorageError,
            OSError,
        ):
            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                'Account creation failed',
                'The account creation did not complete successfully.',
            )
            return

        if (
            account.destination == PublishingDestination.WORDPRESS
            and self._save_wordpress_credentials is not None
        ):
            try:
                self._save_wordpress_credentials.execute(
                    account,
                    password,
                )
            except CredentialStorageError:
                # Account creation succeeded, but credential saving failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account added with credential warning',
                    'The account was added, but credentials could not be saved.',
                )
                return

        if account.destination == PublishingDestination.FACEBOOK:
            try:
                self.save_selected_facebook_page_token(account)
            except CredentialStorageError:
                # Attempt to roll back account creation when the
                # Facebook Page token could not be saved.
                rollback_incomplete = False

                try:
                    self._remove_account.execute(account)
                except AccountNotFoundError:
                    # The account is already absent.
                    pass
                except (AccountStorageError, OSError):
                    # Rollback failed. The account may still exist.
                    rollback_incomplete = True

                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    (
                        "Account creation incomplete"
                        if rollback_incomplete
                        else "Account creation failed"
                    ),
                    (
                        "Credentials could not be saved, "
                        "and account rollback could not be confirmed."
                        if rollback_incomplete
                        else "The account was removed after "
                        "credential storage failed."
                    ),
                )
                return

        if (
            account.destination == PublishingDestination.FACEBOOK
            and facebook_user_token
        ):
            try:
                self.save_facebook_user_access_token(
                    account,
                    facebook_user_token,
                )

            except CredentialStorageError:
                # The account and its publishing credential remain intact.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    "Account added with credential warning",
                    "The account was added, but the Facebook User "
                    "access token could not be saved.",
                )
                return

        if account.destination == PublishingDestination.INSTAGRAM:
            try:
                self.save_instagram_access_token(
                    account,
                    instagram_token,
                )
            except CredentialStorageError:
                # The account exists, but credential saving failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account added with credential warning',
                    'The account was added, but credentials could not be saved.',
                )
                return

        if (
            account.destination == PublishingDestination.INSTAGRAM
            and instagram_user_token
        ):
            try:
                self.save_instagram_user_access_token(
                    account,
                    instagram_user_token,
                )

            except CredentialStorageError:
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    "Account added with credential warning",
                    "The account was added, but the Instagram User "
                    "access token could not be saved.",
                )
                return

        self._refresh_accounts()
        self.account_status.show_success()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account added',
            'The account was added successfully.',
        )
