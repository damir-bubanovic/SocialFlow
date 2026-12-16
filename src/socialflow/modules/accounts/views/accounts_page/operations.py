"""Coordinate account operations and credential persistence."""
from collections.abc import Callable

from .account_creation import AccountCreationCoordinator
from .account_update import AccountUpdateCoordinator

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)

from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.errors import AccountNotFoundError, DuplicateAccountError, InvalidAccountError
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import (
    InstagramIdentityCleanupIncompleteError,
    UpdateInstagramAccountIdentity,
)
from socialflow.modules.accounts.services.update_account_with_instagram_cleanup import InstagramConversionCleanupIncompleteError, UpdateAccountWithInstagramCleanup
from socialflow.modules.accounts.services.delete_wordpress_credentials import DeleteWordPressCredentials
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.save_wordpress_credentials import SaveWordPressCredentials
from socialflow.modules.accounts.services.save_facebook_credentials import SaveFacebookCredentials
from socialflow.modules.accounts.services.delete_facebook_credentials import DeleteFacebookCredentials
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.modules.accounts.services.get_facebook_credentials import GetFacebookCredentials
from socialflow.modules.accounts.services.save_instagram_credentials import SaveInstagramCredentials
from socialflow.modules.accounts.services.delete_instagram_credentials import DeleteInstagramCredentials
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import RemoveAccountWithCredentialCleanup
from socialflow.modules.accounts.services.errors import AccountCredentialCleanupIncompleteError


class AccountOperationsCoordinator:
    """Preserve account and credential transaction boundaries."""

    def __init__(
        self, *,
        account_form: AccountForm,
        account_list: AccountList,
        account_status: AccountStatus,
        refresh_accounts: Callable[[], None],
        accounts_changed: Callable[[], None],
        notify: Callable[[Notification], None],
        add_account: Callable[[], AddAccount],
        list_accounts: Callable[[], ListAccounts],
        remove_account: Callable[[], RemoveAccount],
        update_account: Callable[[], UpdateAccount],
        save_wordpress_credentials: Callable[[], SaveWordPressCredentials | None],
        save_facebook_credentials: Callable[[], SaveFacebookCredentials | None],
        save_instagram_credentials: Callable[[], SaveInstagramCredentials | None],
        delete_wordpress_credentials: Callable[[], DeleteWordPressCredentials | None],
        delete_facebook_credentials: Callable[[], DeleteFacebookCredentials | None],
        delete_instagram_credentials: Callable[[], DeleteInstagramCredentials | None],
        get_facebook_credentials: Callable[[], GetFacebookCredentials | None],
        remove_account_with_credential_cleanup: Callable[[], RemoveAccountWithCredentialCleanup | None],
        update_account_with_instagram_cleanup: Callable[[], UpdateAccountWithInstagramCleanup | None],
        update_instagram_account_identity: Callable[
            [], UpdateInstagramAccountIdentity | None
        ],
    ) -> None:
        self.account_form = account_form
        self.account_list = account_list
        self.account_status = account_status
        self._refresh_accounts = refresh_accounts
        self._accounts_changed = accounts_changed
        self._notify = notify
        self._resolve_add_account = add_account
        self._resolve_list_accounts = list_accounts
        self._resolve_remove_account = remove_account
        self._resolve_update_account = update_account
        self._resolve_save_wordpress_credentials = save_wordpress_credentials
        self._resolve_save_facebook_credentials = save_facebook_credentials
        self._resolve_save_instagram_credentials = save_instagram_credentials
        self._resolve_delete_wordpress_credentials = delete_wordpress_credentials
        self._resolve_delete_facebook_credentials = delete_facebook_credentials
        self._resolve_delete_instagram_credentials = delete_instagram_credentials
        self._resolve_get_facebook_credentials = get_facebook_credentials
        self._resolve_remove_account_with_credential_cleanup = remove_account_with_credential_cleanup
        self._resolve_update_account_with_instagram_cleanup = update_account_with_instagram_cleanup
        self._resolve_update_instagram_account_identity = (
            update_instagram_account_identity
        )

        self._creation = AccountCreationCoordinator(
            account_form=self.account_form,
            account_status=self.account_status,
            refresh_accounts=lambda: self._refresh_accounts(),
            accounts_changed=lambda: self._accounts_changed(),
            notify_outcome=lambda severity, title, message: (
                self._notify_outcome(severity, title, message)
            ),
            add_account=lambda: self._add_account,
            remove_account=lambda: self._remove_account,
            save_wordpress_credentials=lambda: (
                self._save_wordpress_credentials
            ),
            save_selected_facebook_page_token=lambda account: (
                self.save_selected_facebook_page_token(account)
            ),
            save_instagram_access_token=lambda account, token: (
                self.save_instagram_access_token(account, token)
            ),
        )

        self._update_workflow = AccountUpdateCoordinator(
            account_form=self.account_form,
            account_list=self.account_list,
            account_status=self.account_status,
            refresh_accounts=lambda: self._refresh_accounts(),
            accounts_changed=lambda: self._accounts_changed(),
            notify_outcome=lambda severity, title, message: (
                self._notify_outcome(severity, title, message)
            ),
            list_accounts=lambda: self._list_accounts,
            update_account=lambda: self._update_account,
            save_wordpress_credentials=lambda: (
                self._save_wordpress_credentials
            ),
            save_facebook_credentials=lambda: (
                self._save_facebook_credentials
            ),
            delete_wordpress_credentials=lambda: (
                self._delete_wordpress_credentials
            ),
            delete_facebook_credentials=lambda: (
                self._delete_facebook_credentials
            ),
            delete_instagram_credentials=lambda: (
                self._delete_instagram_credentials
            ),
            get_facebook_credentials=lambda: (
                self._get_facebook_credentials
            ),
            update_account_with_instagram_cleanup=lambda: (
                self._update_account_with_instagram_cleanup
            ),
            update_instagram_account_identity=lambda: (
                self._update_instagram_account_identity
            ),
            save_selected_facebook_page_token=lambda account: (
                self.save_selected_facebook_page_token(account)
            ),
            save_instagram_access_token=lambda account, token: (
                self.save_instagram_access_token(account, token)
            ),
        )

    def _notify_outcome(
        self,
        severity: NotificationSeverity,
        title: str,
        message: str,
    ) -> None:
        """Publish a credential-safe account operation outcome."""
        self._notify(
            Notification(
                severity=severity,
                title=title,
                message=message,
                source="accounts",
            )
        )

    @property
    def _add_account(self) -> AddAccount:
        return self._resolve_add_account()

    @property
    def _list_accounts(self) -> ListAccounts:
        return self._resolve_list_accounts()

    @property
    def _remove_account(self) -> RemoveAccount:
        return self._resolve_remove_account()

    @property
    def _update_account(self) -> UpdateAccount:
        return self._resolve_update_account()

    @property
    def _save_wordpress_credentials(self) -> SaveWordPressCredentials | None:
        return self._resolve_save_wordpress_credentials()

    @property
    def _save_facebook_credentials(self) -> SaveFacebookCredentials | None:
        return self._resolve_save_facebook_credentials()

    @property
    def _save_instagram_credentials(self) -> SaveInstagramCredentials | None:
        return self._resolve_save_instagram_credentials()

    @property
    def _delete_wordpress_credentials(self) -> DeleteWordPressCredentials | None:
        return self._resolve_delete_wordpress_credentials()

    @property
    def _delete_facebook_credentials(self) -> DeleteFacebookCredentials | None:
        return self._resolve_delete_facebook_credentials()

    @property
    def _delete_instagram_credentials(self) -> DeleteInstagramCredentials | None:
        return self._resolve_delete_instagram_credentials()

    @property
    def _get_facebook_credentials(self) -> GetFacebookCredentials | None:
        return self._resolve_get_facebook_credentials()

    @property
    def _remove_account_with_credential_cleanup(self) -> RemoveAccountWithCredentialCleanup | None:
        return self._resolve_remove_account_with_credential_cleanup()

    @property
    def _update_account_with_instagram_cleanup(self) -> UpdateAccountWithInstagramCleanup | None:
        return self._resolve_update_account_with_instagram_cleanup()

    @property
    def _update_instagram_account_identity(
        self,
    ) -> UpdateInstagramAccountIdentity | None:
        return self._resolve_update_instagram_account_identity()

    def save_selected_facebook_page_token(
        self,
        account: Account,
    ) -> None:
        """Store a selected Facebook Page token securely."""
        if account.destination != PublishingDestination.FACEBOOK:
            return

        token = self.account_form.selected_facebook_page_token()
        if not token:
            return

        service = self._save_facebook_credentials
        if service is None:
            raise CredentialStorageError(
                "Secure Facebook credential storage is unavailable."
            )

        service.execute(account, token)

    def save_instagram_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save a supplied Instagram token securely."""
        if account.destination != PublishingDestination.INSTAGRAM:
            return False

        if not access_token.strip():
            return False

        service = self._save_instagram_credentials
        if service is None:
            raise CredentialStorageError(
                "Secure Instagram credential storage is unavailable."
            )

        return service.execute(account, access_token)

    def handle_add_account(self) -> None:
        """Delegate account creation to its dedicated workflow."""
        self._creation.create()

    def handle_update_account(self) -> None:
        """Delegate account updates to their dedicated workflow."""
        self._update_workflow.update()

    def handle_remove_account(self) -> None:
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
            self._refresh_accounts()
            self.account_status.show_remove_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.WARNING,
                'Account removed with cleanup warning',
                'The account was removed, but credential cleanup is incomplete.',
            )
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
            self._refresh_accounts()
            self.account_status.show_removed()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.SUCCESS,
                'Account removed',
                'The account was removed successfully.',
            )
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
                self._refresh_accounts()
                self.account_status.show_remove_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account removed with cleanup warning',
                    'The account was removed, but credential cleanup is incomplete.',
                )
                return

        if (
                account.destination == PublishingDestination.FACEBOOK
                and self._delete_facebook_credentials is not None
        ):
            try:
                self._delete_facebook_credentials.execute(account)
            except CredentialStorageError:
                self._refresh_accounts()
                self.account_status.show_remove_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account removed with cleanup warning',
                    'The account was removed, but credential cleanup is incomplete.',
                )
                return

        if (
            account.destination == PublishingDestination.INSTAGRAM
            and self._delete_instagram_credentials is not None
        ):
            try:
                self._delete_instagram_credentials.execute(account)
            except CredentialStorageError:
                self._refresh_accounts()
                self.account_status.show_remove_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account removed with cleanup warning',
                    'The account was removed, but credential cleanup is incomplete.',
                )
                return

        self._refresh_accounts()
        self.account_status.show_removed()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account removed',
            'The account was removed successfully.',
        )