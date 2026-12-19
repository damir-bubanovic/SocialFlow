"""Coordinate account updates and credential transactions."""

from collections.abc import Callable

from .facebook_credential_transaction import (
    FacebookCredentialTransaction,
    FacebookCredentialUpdateState,
)
from socialflow.application.notifications.notification import NotificationSeverity
from socialflow.modules.accounts.services.errors import AccountNotFoundError, DuplicateAccountError, InvalidAccountError
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import InstagramIdentityCleanupIncompleteError, UpdateInstagramAccountIdentity
from socialflow.modules.accounts.services.update_account_with_credential_cleanup import AccountConversionCleanupIncompleteError, UpdateAccountWithCredentialCleanup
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
from socialflow.modules.accounts.services.delete_instagram_credentials import DeleteInstagramCredentials


class AccountUpdateCoordinator:
    """Coordinate account updates and credential transaction outcomes."""

    def __init__(
        self,
        *,
        account_form: AccountForm,
        account_list: AccountList,
        account_status: AccountStatus,
        refresh_accounts: Callable[[], None],
        accounts_changed: Callable[[], None],
        notify_outcome: Callable[[NotificationSeverity, str, str], None],
        list_accounts: Callable[[], ListAccounts],
        update_account: Callable[[], UpdateAccount],
        save_wordpress_credentials: Callable[
            [], SaveWordPressCredentials | None
        ],
        save_facebook_credentials: Callable[
            [], SaveFacebookCredentials | None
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
        get_facebook_credentials: Callable[
            [], GetFacebookCredentials | None
        ],
        update_account_with_credential_cleanup: Callable[
            [], UpdateAccountWithCredentialCleanup | None
        ],
        update_instagram_account_identity: Callable[
            [], UpdateInstagramAccountIdentity | None
        ],
        save_selected_facebook_page_token: Callable[[Account], None],
        save_facebook_user_access_token: Callable[[Account, str], bool],
        save_instagram_access_token: Callable[[Account, str], bool],
        save_instagram_user_access_token: Callable[[Account, str], bool],
    ) -> None:
        self.account_form = account_form
        self.account_list = account_list
        self.account_status = account_status
        self._refresh_accounts = refresh_accounts
        self._accounts_changed = accounts_changed
        self._notify_outcome = notify_outcome
        self._resolve_list_accounts = list_accounts
        self._resolve_update_account = update_account
        self._resolve_save_wordpress_credentials = save_wordpress_credentials
        self._resolve_save_facebook_credentials = save_facebook_credentials
        self._resolve_delete_wordpress_credentials = delete_wordpress_credentials
        self._resolve_delete_facebook_credentials = delete_facebook_credentials
        self._resolve_delete_instagram_credentials = delete_instagram_credentials
        self._resolve_get_facebook_credentials = get_facebook_credentials
        self._resolve_update_account_with_credential_cleanup = (
            update_account_with_credential_cleanup
        )
        self._resolve_update_instagram_account_identity = (
            update_instagram_account_identity
        )
        self.save_selected_facebook_page_token = save_selected_facebook_page_token
        self.save_facebook_user_access_token = (
            save_facebook_user_access_token
        )
        self.save_instagram_access_token = save_instagram_access_token
        self.save_instagram_user_access_token = (
            save_instagram_user_access_token
        )

        self._facebook_transaction = FacebookCredentialTransaction(
            account_form=self.account_form,
            account_status=self.account_status,
            refresh_accounts=lambda: self._refresh_accounts(),
            accounts_changed=lambda: self._accounts_changed(),
            notify_outcome=lambda severity, title, message: (
                self._notify_outcome(severity, title, message)
            ),
            list_accounts=lambda: self._list_accounts,
            get_facebook_credentials=lambda: self._get_facebook_credentials,
            save_facebook_credentials=lambda: self._save_facebook_credentials,
            delete_facebook_credentials=lambda: self._delete_facebook_credentials,
            save_selected_facebook_page_token=lambda account: (
                self.save_selected_facebook_page_token(account)
            ),
        )

    @property
    def _list_accounts(self) -> ListAccounts:
        return self._resolve_list_accounts()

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
    def _update_account_with_credential_cleanup(self) -> UpdateAccountWithCredentialCleanup | None:
        return self._resolve_update_account_with_credential_cleanup()

    @property
    def _update_instagram_account_identity(
        self,
    ) -> UpdateInstagramAccountIdentity | None:
        return self._resolve_update_instagram_account_identity()

    def _handle_instagram_identity_replacement(
        self,
        current: Account,
        updated: Account,
        access_token: str,
        instagram_user_token: str,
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

        if not self._persist_instagram_user_token(
            current,
            updated,
            instagram_user_token,
        ):
            return

        self._refresh_accounts()
        self.account_status.show_updated()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            "Account updated",
            "The account was updated successfully.",
        )

    def update(self) -> None:
        """Update an account and manage its WordPress credentials."""
        current = self.account_list.selected_account()

        if current is None:
            return

        updated = self.account_form.account()
        facebook_user_token = (
            self.account_form.facebook_user_access_token()
            if updated.destination == PublishingDestination.FACEBOOK
            else ""
        )
        password = self.account_form.wordpress_application_password()

        instagram_user_token = (
            self.account_form.instagram_user_access_token_for_save()
            if updated.destination == PublishingDestination.INSTAGRAM
            else ""
        )

        instagram_token = self.account_form.take_instagram_access_token()

        if self._handle_instagram_identity_change(
                current,
                updated,
                instagram_token,
                instagram_user_token,
        ):
            return

        facebook_state = self._facebook_transaction.prepare(
            current,
            updated,
        )

        if facebook_state is None:
            return

        if not self._persist_account_update(
            current,
            updated,
            facebook_state,
        ):
            return
        if not self._persist_updated_credentials(
            current,
            updated,
            password,
            instagram_token,
            facebook_user_token,
        ):
            return

        if not self._cleanup_obsolete_credentials(
            current,
            updated,
        ):
            return

        if not self._persist_instagram_user_token(
            current,
            updated,
            instagram_user_token,
        ):
            return

        self._refresh_accounts()
        self.account_status.show_updated()
        self._accounts_changed()
        self._notify_outcome(
            NotificationSeverity.SUCCESS,
            'Account updated',
            'The account was updated successfully.',
        )

    def _persist_instagram_user_token(
        self,
        current: Account,
        updated: Account,
        access_token: str,
    ) -> bool:
        """Save a newly supplied discovery credential after updating."""
        if (
            updated.destination != PublishingDestination.INSTAGRAM
            or not access_token.strip()
        ):
            return True

        instagram_account = Account(
            name=updated.name.strip(),
            destination=PublishingDestination.INSTAGRAM,
            id=current.id,
            instagram_config=updated.instagram_config,
        )

        try:
            self.save_instagram_user_access_token(
                instagram_account,
                access_token,
            )

        except CredentialStorageError:
            self._refresh_accounts()
            self.account_status.show_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.WARNING,
                "Account updated with credential warning",
                "The account was updated, but the Instagram User "
                "access token could not be saved.",
            )
            return False

        return True

    def _persist_updated_credentials(
        self,
        current: Account,
        updated: Account,
        password: str,
        instagram_token: str,
        facebook_user_token: str,
    ) -> bool:
        """Persist credentials after account metadata is updated."""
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
                return False

        if (
            updated.destination == PublishingDestination.FACEBOOK
            and facebook_user_token
        ):
            facebook_account = Account(
                name=updated.name.strip(),
                destination=PublishingDestination.FACEBOOK,
                id=current.id,
                facebook_config=updated.facebook_config,
            )

            try:
                self.save_facebook_user_access_token(
                    facebook_account,
                    facebook_user_token,
                )

            except CredentialStorageError:
                self._refresh_accounts()
                self.account_status.show_error()
                self._accounts_changed()
                self._notify_outcome(
                    NotificationSeverity.WARNING,
                    "Account updated with credential warning",
                    "The account was updated, but the Facebook User "
                    "access token could not be saved.",
                )
                return False

        if updated.destination == PublishingDestination.INSTAGRAM:
            instagram_account = Account(
                name=updated.name.strip(),
                destination=PublishingDestination.INSTAGRAM,
                id=current.id,
                instagram_config=updated.instagram_config,
            )

            try:
                self.save_instagram_access_token(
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
                return False

        return True

    def _cleanup_obsolete_credentials(
        self,
        current: Account,
        updated: Account,
    ) -> bool:
        """Remove obsolete credentials after a provider conversion."""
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
                return False

        if (
                current.destination == PublishingDestination.FACEBOOK
                and updated.destination != PublishingDestination.FACEBOOK
                and self._update_account_with_credential_cleanup is None
        ):
            delete_credentials = self._delete_facebook_credentials

            if delete_credentials is not None:
                try:
                    delete_credentials.execute(current)
                    delete_credentials.delete_user_access_token(
                        current
                    )

                except CredentialStorageError:
                    self._refresh_accounts()
                    self.account_status.show_error()
                    self._accounts_changed()
                    self._notify_outcome(
                        NotificationSeverity.WARNING,
                        'Account updated with cleanup warning',
                        'The account was updated, but credential cleanup is incomplete.',
                    )
                    return False

        # Legacy fallback for callers without the crash-safe
        # Instagram conversion service.
        if (
                current.destination == PublishingDestination.INSTAGRAM
                and updated.destination != PublishingDestination.INSTAGRAM
                and self._update_account_with_credential_cleanup is None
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
                return False

            try:
                self._delete_instagram_credentials.delete_account_credentials(
                    current
                )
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
                return False

        return True

    def _handle_instagram_identity_change(
        self,
        current: Account,
        updated: Account,
        instagram_token: str,
        instagram_user_token: str,
    ) -> bool:
        """Handle Instagram identity validation and replacement."""
        if (
            updated.destination == PublishingDestination.INSTAGRAM
            and (
                current.destination == PublishingDestination.INSTAGRAM
                or instagram_token.strip()
            )
            and (
                updated.instagram_config is None
                or not updated.instagram_config.is_complete()
            )
        ):
            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                "Account update failed",
                "A valid Instagram user ID is required.",
            )
            return True

        if (
            current.destination == PublishingDestination.INSTAGRAM
            and updated.destination == PublishingDestination.INSTAGRAM
        ):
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
                    return True

                self._handle_instagram_identity_replacement(
                    current,
                    updated,
                    instagram_token,
                    instagram_user_token,
                )
                return True

        return False

    def _persist_account_update(
        self,
        current: Account,
        updated: Account,
        facebook_state: FacebookCredentialUpdateState,
    ) -> bool:
        """Persist account metadata and handle credential rollback."""
        try:
            if (
                current.destination in (
                PublishingDestination.FACEBOOK,
                PublishingDestination.INSTAGRAM,
            )
                and updated.destination != current.destination
                and self._update_account_with_credential_cleanup is not None
            ):
                self._update_account_with_credential_cleanup.execute(
                    current,
                    updated,
                )
            else:
                self._update_account.execute(
                    current,
                    updated,
                )
        except AccountConversionCleanupIncompleteError:
            # Account metadata was updated, but obsolete credentials
            # still require cleanup. Startup recovery will retry it.
            self._refresh_accounts()
            self.account_status.show_error()
            self._accounts_changed()
            self._notify_outcome(
                NotificationSeverity.WARNING,
                'Account updated with cleanup warning',
                'The account was updated, but credential cleanup is incomplete.',
            )
            return False

        except (

                AccountNotFoundError,

                DuplicateAccountError,

                InvalidAccountError,

                AccountStorageError,

                OSError,

        ):
            if not self._facebook_transaction.rollback_after_update_failure(
                current,
                facebook_state,
            ):
                return False


            self.account_status.show_error()
            self._notify_outcome(
                NotificationSeverity.ERROR,
                'Account update failed',
                'The account update did not complete successfully.',
            )
            return False

        return True
