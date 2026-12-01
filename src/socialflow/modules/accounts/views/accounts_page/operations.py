"""Coordinate account operations and credential persistence."""
from collections.abc import Callable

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

    def _save_selected_facebook_page_token(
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

    def _save_instagram_access_token(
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

    def _handle_add_account(self) -> None:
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
        password = self.account_form.wordpress_application_password()
        instagram_token = self.account_form.instagram_access_token()
        self.account_form.instagram_access_token_input.clear()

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
                self._save_selected_facebook_page_token(account)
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

        if account.destination == PublishingDestination.INSTAGRAM:
            try:
                self._save_instagram_access_token(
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

        self._refresh_accounts()
        self.account_status.show_success()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account added',
            'The account was added successfully.',
        )

    def _handle_instagram_identity_replacement(
        self,
        current: Account,
        updated: Account,
        access_token: str,
    ) -> None:
        service = self._update_instagram_account_identity

        if service is None:
            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                "Account update failed",
                "Instagram identity replacement is unavailable.",
            )
            return

        try:
            service.execute(current, updated, access_token)

        except InstagramIdentityCleanupIncompleteError:
            self._refresh_accounts()
            self.account_status.show_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.WARNING,
                "Account updated with cleanup warning",
                "The account was updated, but credential cleanup is incomplete.",
            )
            return

        except (
            AccountNotFoundError,
            DuplicateAccountError,
            InvalidAccountError,
            AccountStorageError,
            CredentialStorageError,
            OSError,
        ):
            self._refresh_accounts()
            self.account_status.show_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                "Account update failed",
                "The Instagram identity replacement did not complete successfully.",
            )
            return

        self._refresh_accounts()
        self.account_status.show_updated()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            "Account updated",
            "The account was updated successfully.",
        )

    def _handle_update_account(self) -> None:
        """Update an account and manage its WordPress credentials."""
        current = self.account_list.selected_account()

        if current is None:
            return

        updated = self.account_form.account()
        password = self.account_form.wordpress_application_password()
        instagram_token = self.account_form.instagram_access_token()
        self.account_form.instagram_access_token_input.clear()

        if (
                current.destination == PublishingDestination.INSTAGRAM
                and updated.destination == PublishingDestination.INSTAGRAM
        ):
            if (
                updated.instagram_config is None
                or not updated.instagram_config.is_complete()
            ):
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    "Account update failed",
                    "A valid Instagram user ID is required.",
                )
                return

            old_instagram_user_id = (
                current.instagram_config.instagram_user_id.strip()
                if current.instagram_config is not None
                else ""
            )
            new_instagram_user_id = (
                updated.instagram_config.instagram_user_id.strip()
                if updated.instagram_config is not None
                else ""
            )

            if old_instagram_user_id != new_instagram_user_id:
                if not instagram_token.strip():
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        "Account update failed",
                        "Changing the Instagram user ID requires "
                        "a replacement access token.",
                    )
                    return

                self._handle_instagram_identity_replacement(
                    current,
                    updated,
                    instagram_token,
                )
                return

        if (
                current.destination == PublishingDestination.FACEBOOK
                and updated.destination == PublishingDestination.FACEBOOK
        ):
            old_page_id = (
                current.facebook_config.page_id
                if current.facebook_config is not None
                else ""
            )
            new_page_id = (
                updated.facebook_config.page_id
                if updated.facebook_config is not None
                else ""
            )

            if (
                    old_page_id != new_page_id
                    and not self.account_form.selected_facebook_page_token()
            ):
                if self._get_facebook_credentials is not None:
                    try:
                        existing_token = (
                            self._get_facebook_credentials.execute(current)
                        )
                    except CredentialStorageError:
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return

                    if (
                            existing_token
                            and self._delete_facebook_credentials is None
                    ):
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return

        # Preserve the old token so it can be restored if updating fails.
        previous_facebook_token: str | None = None
        old_facebook_token_deleted = False
        replacement_facebook_token_saved = False
        facebook_account: Account | None = None

        if (
                current.destination == PublishingDestination.FACEBOOK
                and updated.destination == PublishingDestination.FACEBOOK
                and current.facebook_config is not None
                and updated.facebook_config is not None
                and (
                current.facebook_config.page_id
                != updated.facebook_config.page_id
        )
                and not self.account_form.selected_facebook_page_token()
                and self._delete_facebook_credentials is not None
        ):
            if (
                    self._get_facebook_credentials is None
                    or self._save_facebook_credentials is None
            ):
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return

            try:
                previous_facebook_token = (
                    self._get_facebook_credentials.execute(current)
                )

                self._delete_facebook_credentials.execute(current)
                old_facebook_token_deleted = True

            except CredentialStorageError:
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return

        # Save a selected replacement Page token before updating the account.
        if updated.destination == PublishingDestination.FACEBOOK:
            selected_token = (
                self.account_form.selected_facebook_page_token()
            )

            if selected_token:
                if current.destination == PublishingDestination.FACEBOOK:
                    if (
                            self._get_facebook_credentials is None
                            or self._delete_facebook_credentials is None
                    ):
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return

                    try:
                        previous_facebook_token = (
                            self._get_facebook_credentials.execute(current)
                        )
                    except CredentialStorageError:
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return

                facebook_account = Account(
                    name=updated.name.strip(),
                    destination=updated.destination,
                    id=current.id,
                    facebook_config=updated.facebook_config,
                )

                try:
                    self._save_selected_facebook_page_token(
                        facebook_account
                    )
                    replacement_facebook_token_saved = True
                except CredentialStorageError:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )
                    return

        try:
            if (
                    current.destination == PublishingDestination.INSTAGRAM
                    and updated.destination != PublishingDestination.INSTAGRAM
                    and self._update_account_with_instagram_cleanup is not None
            ):
                self._update_account_with_instagram_cleanup.execute(
                    current,
                    updated,
                )
            else:
                self._update_account.execute(
                    current,
                    updated,
                )
        except InstagramConversionCleanupIncompleteError:
            # Account metadata was updated, but the obsolete Instagram token
            # still requires cleanup. Startup recovery will retry it.
            self._refresh_accounts()
            self.account_status.show_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.WARNING,
                'Account updated with cleanup warning',
                'The account was updated, but credential cleanup is incomplete.',
            )
            return


        except (

                AccountNotFoundError,

                DuplicateAccountError,

                InvalidAccountError,

                AccountStorageError,

                OSError,

        ):

            # An update error does not necessarily mean the account

            # metadata was left unchanged. Verify persisted state

            # before rolling back a replacement Facebook credential.

            if replacement_facebook_token_saved:

                try:

                    persisted_accounts = self._list_accounts.execute()

                except (AccountStorageError, OSError):

                    # Without a reliable persisted state, deleting the

                    # replacement token could destroy a valid credential.

                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )

                    return

                persisted_account = next(

                    (

                        account

                        for account in persisted_accounts

                        if account.id == current.id

                    ),

                    None,

                )

                if persisted_account is None:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )

                    return

                if persisted_account.destination != current.destination:
                    # The conversion may have persisted despite the

                    # exception. Keep the replacement Facebook token.

                    self._refresh_accounts()

                    self.account_status.show_error()

                    self._accounts_changed()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )

                    return

            if replacement_facebook_token_saved:
                try:
                    if previous_facebook_token is not None:
                        if self._save_facebook_credentials is None:
                            self.account_status.show_error()
                            self._notify_outcome(
                                NotificationSeverity.ERROR,
                                'Account update failed',
                                'The account update did not complete successfully.',
                            )
                            return

                        self._save_facebook_credentials.execute(
                            current,
                            previous_facebook_token,
                        )
                    elif (
                            self._delete_facebook_credentials is not None
                            and facebook_account is not None
                        ):
                        self._delete_facebook_credentials.execute(
                            facebook_account
                        )

                except CredentialStorageError:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )
                    return

            elif old_facebook_token_deleted and previous_facebook_token:
                if self._save_facebook_credentials is None:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )
                    return

                try:
                    self._save_facebook_credentials.execute(
                        current,
                        previous_facebook_token,
                    )
                except CredentialStorageError:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )
                    return

            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                'Account update failed',
                'The account update did not complete successfully.',
            )
            return

        # Save credentials when the updated account is WordPress.
        if (
            updated.destination == PublishingDestination.WORDPRESS
            and self._save_wordpress_credentials is not None
        ):
            try:
                # Preserve the existing account UUID and WordPress configuration.
                self._save_wordpress_credentials.execute(
                    Account(
                        name=updated.name.strip(),
                        destination=updated.destination,
                        id=current.id,
                        wordpress_config=(
                            updated.wordpress_config.normalized()
                            if updated.wordpress_config is not None
                            else None
                        ),
                    ),
                    password,
                )

            except CredentialStorageError:
                # Account update succeeded, but credential saving failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with credential warning',
                    'The account was updated, but credentials could not be saved.',
                )
                return

        if updated.destination == PublishingDestination.INSTAGRAM:
            instagram_account = Account(
                name=updated.name.strip(),
                destination=PublishingDestination.INSTAGRAM,
                id=current.id,
                instagram_config=updated.instagram_config,
            )

            try:
                self._save_instagram_access_token(
                    instagram_account,
                    instagram_token,
                )
            except CredentialStorageError:
                # Account update succeeded, but credential saving failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with credential warning',
                    'The account was updated, but credentials could not be saved.',
                )
                return

        # Delete obsolete credentials when converting away from WordPress.
        if (
            current.destination == PublishingDestination.WORDPRESS
            and updated.destination != PublishingDestination.WORDPRESS
            and self._delete_wordpress_credentials is not None
        ):
            try:
                self._delete_wordpress_credentials.execute(current)
            except CredentialStorageError:
                # Account update succeeded, but credential cleanup failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with cleanup warning',
                    'The account was updated, but credential cleanup is incomplete.',
                )
                return

        if (
                current.destination == PublishingDestination.FACEBOOK
                and updated.destination != PublishingDestination.FACEBOOK
                and self._delete_facebook_credentials is not None
        ):
            try:
                self._delete_facebook_credentials.execute(current)
            except CredentialStorageError:
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with cleanup warning',
                    'The account was updated, but credential cleanup is incomplete.',
                )
                return

        # Legacy fallback for callers without the crash-safe
        # Instagram conversion service.
        if (
                current.destination == PublishingDestination.INSTAGRAM
                and updated.destination != PublishingDestination.INSTAGRAM
                and self._update_account_with_instagram_cleanup is None
        ):
            if self._delete_instagram_credentials is None:
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with cleanup warning',
                    'The account was updated, but credential cleanup is incomplete.',
                )
                return

            try:
                self._delete_instagram_credentials.execute(current)
            except CredentialStorageError:
                # Account metadata was updated, but token cleanup failed.
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    'Account updated with cleanup warning',
                    'The account was updated, but credential cleanup is incomplete.',
                )
                return

        self._refresh_accounts()
        self.account_status.show_updated()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account updated',
            'The account was updated successfully.',
        )

    def _handle_remove_account(self) -> None:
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
