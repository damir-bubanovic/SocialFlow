"""Coordinate account removal and credential cleanup."""

from collections.abc import Callable

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.delete_facebook_credentials import DeleteFacebookCredentials
from socialflow.modules.accounts.services.delete_instagram_credentials import DeleteInstagramCredentials
from socialflow.modules.accounts.services.delete_wordpress_credentials import DeleteWordPressCredentials
from socialflow.modules.accounts.services.errors import (
    AccountCredentialCleanupIncompleteError,
    AccountNotFoundError,
)
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus


class AccountRemovalCoordinator:
    """Coordinate account removal and its presentation outcomes."""

    def __init__(
        self,
        *,
        account_list: AccountList,
        account_status: AccountStatus,
        refresh_accounts: Callable[[], None],
        accounts_changed: Callable[[], None],
        notify_outcome: Callable[[NotificationSeverity, str, str], None],
        remove_account: Callable[[], RemoveAccount],
        remove_account_with_credential_cleanup: Callable[
            [], RemoveAccountWithCredentialCleanup | None
        ],
        delete_wordpress_credentials: Callable[
            [], DeleteWordPressCredentials | None
        ],
        delete_facebook_credentials: Callable[
            [], DeleteFacebookCredentials | None
        ],
        delete_instagram_credentials: Callable[
            [], DeleteInstagramCredentials | None
        ],
    ) -> None:
        self.account_list = account_list
        self.account_status = account_status
        self._refresh_accounts = refresh_accounts
        self._accounts_changed = accounts_changed
        self._notify_outcome = notify_outcome
        self._resolve_remove_account = remove_account
        self._resolve_remove_account_with_credential_cleanup = (
            remove_account_with_credential_cleanup
        )
        self._resolve_delete_wordpress_credentials = (
            delete_wordpress_credentials
        )
        self._resolve_delete_facebook_credentials = (
            delete_facebook_credentials
        )
        self._resolve_delete_instagram_credentials = (
            delete_instagram_credentials
        )

    @property
    def _remove_account(self) -> RemoveAccount:
        return self._resolve_remove_account()

    @property
    def _remove_account_with_credential_cleanup(self) -> RemoveAccountWithCredentialCleanup | None:
        return self._resolve_remove_account_with_credential_cleanup()

    @property
    def _delete_wordpress_credentials(self) -> DeleteWordPressCredentials | None:
        return self._resolve_delete_wordpress_credentials()

    @property
    def _delete_facebook_credentials(self) -> DeleteFacebookCredentials | None:
        return self._resolve_delete_facebook_credentials()

    @property
    def _delete_instagram_credentials(self) -> DeleteInstagramCredentials | None:
        return self._resolve_delete_instagram_credentials()

    def remove(self) -> None:
        """Remove the selected account and clean up WordPress credentials."""
        account = self.account_list.selected_account()

        if account is None:
            return

        try:
            if self._remove_account_with_credential_cleanup is not None:
                self._remove_account_with_credential_cleanup.execute(account)
            else:
                self._remove_account.execute(account)
        except AccountCredentialCleanupIncompleteError:
            # The account was removed, but credential cleanup is incomplete.
            self._report_cleanup_warning()
            return
        except (
            AccountNotFoundError,
            AccountStorageError,
            OSError,
        ):
            # Account removal did not complete.
            self.account_status.show_remove_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                'Account removal failed',
                'The account removal did not complete successfully.',
            )
            return

        if self._remove_account_with_credential_cleanup is not None:
            self._report_success()
            return

        # Only delete credentials after successful account removal.
        if (
            account.destination == PublishingDestination.WORDPRESS
            and self._delete_wordpress_credentials is not None
        ):
            try:
                self._delete_wordpress_credentials.execute(account)
            except CredentialStorageError:
                # Account removal succeeded, but credential cleanup failed.
                self._report_cleanup_warning()
                return

        if account.destination == PublishingDestination.FACEBOOK:
            delete_credentials = self._delete_facebook_credentials

            if delete_credentials is not None:
                try:
                    delete_credentials.execute(account)
                    delete_credentials.delete_user_access_token(
                        account
                    )
                except CredentialStorageError:
                    self._report_cleanup_warning()
                    return

        if (
            account.destination == PublishingDestination.INSTAGRAM
            and self._delete_instagram_credentials is not None
        ):
            try:
                self._delete_instagram_credentials.delete_account_credentials(
                    account
                )
            except CredentialStorageError:
                self._report_cleanup_warning()
                return

        self._report_success()


    def _report_cleanup_warning(self) -> None:
        """Report successful removal with incomplete credential cleanup."""
        self._refresh_accounts()
        self.account_status.show_remove_error()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.WARNING,
            'Account removed with cleanup warning',
            'The account was removed, but credential cleanup is incomplete.',
        )

    def _report_success(self) -> None:
        """Report successful account removal."""
        self._refresh_accounts()
        self.account_status.show_removed()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account removed',
            'The account was removed successfully.',
        )
