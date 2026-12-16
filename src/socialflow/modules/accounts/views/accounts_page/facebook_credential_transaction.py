"""Manage Facebook credentials during account updates."""

from collections.abc import Callable
from dataclasses import dataclass
from socialflow.application.notifications.notification import NotificationSeverity
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.save_facebook_credentials import SaveFacebookCredentials
from socialflow.modules.accounts.services.delete_facebook_credentials import DeleteFacebookCredentials
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.modules.accounts.services.get_facebook_credentials import GetFacebookCredentials


@dataclass(slots=True, repr=False)
class FacebookCredentialUpdateState:
    """Track credentials changed during a single account update."""

    previous_facebook_token: str | None = None
    old_facebook_token_deleted: bool = False
    replacement_facebook_token_saved: bool = False
    facebook_account: Account | None = None


class FacebookCredentialTransaction:
    """Coordinate Facebook credential preparation and rollback."""

    def __init__(
        self,
        *,
        account_form: AccountForm,
        account_status: AccountStatus,
        refresh_accounts: Callable[[], None],
        accounts_changed: Callable[[], None],
        notify_outcome: Callable[[NotificationSeverity, str, str], None],
        list_accounts: Callable[[], ListAccounts],
        get_facebook_credentials: Callable[
            [], GetFacebookCredentials | None
        ],
        save_facebook_credentials: Callable[
            [], SaveFacebookCredentials | None
        ],
        delete_facebook_credentials: Callable[
            [], DeleteFacebookCredentials | None
        ],
        save_selected_facebook_page_token: Callable[[Account], None],
    ) -> None:
        self.account_form = account_form
        self.account_status = account_status
        self._refresh_accounts = refresh_accounts
        self._accounts_changed = accounts_changed
        self._notify_outcome = notify_outcome
        self._resolve_list_accounts = list_accounts
        self._resolve_get_facebook_credentials = get_facebook_credentials
        self._resolve_save_facebook_credentials = save_facebook_credentials
        self._resolve_delete_facebook_credentials = delete_facebook_credentials
        self.save_selected_facebook_page_token = save_selected_facebook_page_token

    @property
    def _list_accounts(self) -> ListAccounts:
        return self._resolve_list_accounts()

    @property
    def _get_facebook_credentials(self) -> GetFacebookCredentials | None:
        return self._resolve_get_facebook_credentials()

    @property
    def _save_facebook_credentials(self) -> SaveFacebookCredentials | None:
        return self._resolve_save_facebook_credentials()

    @property
    def _delete_facebook_credentials(self) -> DeleteFacebookCredentials | None:
        return self._resolve_delete_facebook_credentials()

    def prepare(
        self,
        current: Account,
        updated: Account,
    ) -> FacebookCredentialUpdateState | None:
        """Prepare Facebook credentials before metadata persistence."""
        state = FacebookCredentialUpdateState()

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
                        return None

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
                        return None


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
                return None

            try:
                state.previous_facebook_token = (
                    self._get_facebook_credentials.execute(current)
                )

                self._delete_facebook_credentials.execute(current)
                state.old_facebook_token_deleted = True

            except CredentialStorageError:
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return None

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
                        return None

                    try:
                        state.previous_facebook_token = (
                            self._get_facebook_credentials.execute(current)
                        )
                    except CredentialStorageError:
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return None

                state.facebook_account = Account(
                    name=updated.name.strip(),
                    destination=updated.destination,
                    id=current.id,
                    facebook_config=updated.facebook_config,
                )

                try:
                    self.save_selected_facebook_page_token(
                        state.facebook_account
                    )
                    state.replacement_facebook_token_saved = True
                except CredentialStorageError:
                    self.account_status.show_error()
                    self._notify_outcome(
                        NotificationSeverity.ERROR,
                        'Account update failed',
                        'The account update did not complete successfully.',
                    )
                    return None

        return state

    def rollback_after_update_failure(
        self,
        current: Account,
        facebook_state: FacebookCredentialUpdateState,
    ) -> bool:
        """Verify persisted state before rolling back credentials."""
        # An update error does not necessarily mean the account

        # metadata was left unchanged. Verify persisted state

        # before rolling back a replacement Facebook credential.

        if facebook_state.replacement_facebook_token_saved:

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

                return False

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

                return False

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

                return False

        if facebook_state.replacement_facebook_token_saved:
            try:
                if facebook_state.previous_facebook_token is not None:
                    if self._save_facebook_credentials is None:
                        self.account_status.show_error()
                        self._notify_outcome(
                            NotificationSeverity.ERROR,
                            'Account update failed',
                            'The account update did not complete successfully.',
                        )
                        return False

                    self._save_facebook_credentials.execute(
                        current,
                        facebook_state.previous_facebook_token,
                    )
                elif (
                        self._delete_facebook_credentials is not None
                        and facebook_state.facebook_account is not None
                    ):
                    self._delete_facebook_credentials.execute(
                        facebook_state.facebook_account
                    )

            except CredentialStorageError:
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return False

        elif facebook_state.old_facebook_token_deleted and facebook_state.previous_facebook_token:
            if self._save_facebook_credentials is None:
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return False

            try:
                self._save_facebook_credentials.execute(
                    current,
                    facebook_state.previous_facebook_token,
                )
            except CredentialStorageError:
                self.account_status.show_error()
                self._notify_outcome(
                    NotificationSeverity.ERROR,
                    'Account update failed',
                    'The account update did not complete successfully.',
                )
                return False

        return True
