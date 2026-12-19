from collections.abc import Callable

from socialflow.ui.credential_revision_bridge import (
    CredentialRevisionBridge,
)

from PySide6.QtCore import Signal
from PySide6.QtCore import Slot

from .facebook_discovery import FacebookDiscoveryCoordinator
from .instagram_discovery import InstagramDiscoveryCoordinator
from .verification import VerificationCoordinator
from .operations import AccountOperationsCoordinator
from .layout import build_accounts_layout

from PySide6.QtWidgets import (
    QPushButton,
    QWidget,
)

from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import (
    UpdateInstagramAccountIdentity,
)
from socialflow.modules.accounts.services.update_account_with_credential_cleanup import (
    UpdateAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.services.delete_wordpress_credentials import (
    DeleteWordPressCredentials,
)
from socialflow.modules.accounts.services.get_wordpress_credentials import (
    GetWordPressCredentials,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.save_wordpress_credentials import (
    SaveWordPressCredentials,
)
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.modules.accounts.controllers.wordpress_verification_controller import (
    WordPressVerificationController,
)
from socialflow.modules.accounts.controllers.facebook_verification_controller import (
    FacebookVerificationController,
)
from socialflow.modules.accounts.controllers.instagram_verification_controller import (
    InstagramVerificationController,
)
from socialflow.modules.accounts.controllers.facebook_page_discovery_controller import (
    FacebookPageDiscoveryController,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)
from socialflow.modules.accounts.controllers.instagram_account_discovery_controller import (
    InstagramAccountDiscoveryController,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)
from socialflow.ui.icons import set_button_icon


class AccountsPage(QWidget):
    """Page for managing publishing accounts."""

    accounts_changed = Signal()
    verification_finished = Signal()
    notification_requested = Signal(object)

    def __init__(
        self,
        add_account: AddAccount,
        list_accounts: ListAccounts,
        remove_account: RemoveAccount,
        update_account: UpdateAccount,
        parent: QWidget | None = None,
        wordpress_connection_verifier: ConnectionVerifier | None = None,
        save_wordpress_credentials: SaveWordPressCredentials | None = None,
        delete_wordpress_credentials: DeleteWordPressCredentials | None = None,
        get_wordpress_credentials: GetWordPressCredentials | None = None,
        facebook_page_discovery_service: FacebookPageDiscoveryService | None = None,
        save_facebook_credentials: SaveFacebookCredentials | None = None,
        delete_facebook_credentials: DeleteFacebookCredentials | None = None,
        get_facebook_credentials: GetFacebookCredentials | None = None,
        facebook_connection_verifier: ConnectionVerifier | None = None,
        remove_account_with_credential_cleanup: (
                RemoveAccountWithCredentialCleanup | None
        ) = None,
        instagram_connection_verifier: ConnectionVerifier | None = None,
        save_instagram_credentials: SaveInstagramCredentials | None = None,
        get_instagram_credentials: GetInstagramCredentials | None = None,
        delete_instagram_credentials: DeleteInstagramCredentials | None = None,
        update_account_with_credential_cleanup: (
                UpdateAccountWithCredentialCleanup | None
        ) = None,
        update_instagram_account_identity: (
                UpdateInstagramAccountIdentity | None
        ) = None,
        credential_revision_provider: (
            Callable[[str], int | None] | None
        ) = None,
        credential_revision_bridge: (
                CredentialRevisionBridge | None
        ) = None,
        instagram_account_discovery_service: (
                InstagramAccountDiscoveryService | None
        ) = None,
    ) -> None:
        super().__init__(parent)

        self._credential_revision_provider = (
            credential_revision_provider
        )
        self._credential_revision_bridge = (
            credential_revision_bridge
        )

        self._add_account = add_account
        self._list_accounts = list_accounts
        self._remove_account = remove_account
        self._remove_account_with_credential_cleanup = (
            remove_account_with_credential_cleanup
        )
        self._update_account = update_account
        self._wordpress_connection_verifier = wordpress_connection_verifier
        self._save_wordpress_credentials = save_wordpress_credentials
        self._delete_wordpress_credentials = delete_wordpress_credentials
        self._get_wordpress_credentials = get_wordpress_credentials
        self._save_facebook_credentials = save_facebook_credentials
        self._delete_facebook_credentials = delete_facebook_credentials
        self._get_facebook_credentials = get_facebook_credentials
        self._save_instagram_credentials = save_instagram_credentials
        self._get_instagram_credentials = get_instagram_credentials
        self._delete_instagram_credentials = delete_instagram_credentials
        self._update_account_with_credential_cleanup = (
            update_account_with_credential_cleanup
        )
        self._update_instagram_account_identity = (
            update_instagram_account_identity
        )
        self._initialize_provider_controllers(
            wordpress_connection_verifier=wordpress_connection_verifier,
            facebook_connection_verifier=facebook_connection_verifier,
            instagram_connection_verifier=instagram_connection_verifier,
            facebook_page_discovery_service=facebook_page_discovery_service,
            instagram_account_discovery_service=(
                instagram_account_discovery_service
            ),
        )


        self._initialize_account_workflows()

        self._initialize_action_buttons()
        self._initialize_verification_workflow()

        self._connect_credential_revision_signals()

        self._initialize_page_layout()

        self._connect_account_action_signals()

        self._connect_verification_signals()

        self._connect_facebook_discovery_signals()
        self._connect_instagram_discovery_signals()

        self._refresh_accounts()


    def _connect_credential_revision_signals(self) -> None:
        """Connect credential revision events and bridge cleanup."""
        if self._credential_revision_bridge is not None:
            self._credential_revision_bridge.revision_changed.connect(
                self._handle_credential_revision_changed,
            )
            self.destroyed.connect(
                self._credential_revision_bridge.close,
            )

    def _initialize_page_layout(self) -> None:
        """Compose the master-detail account management layout."""
        widgets = build_accounts_layout(
            self,
            account_list=self.account_list,
            account_form=self.account_form,
            verify_button=self.verify_button,
            account_status=self.account_status,
            update_button=self.update_button,
            remove_button=self.remove_button,
        )
        self.accounts_panel = widgets.accounts_panel
        self.accounts_heading = widgets.accounts_heading
        self.new_account_button = widgets.new_account_button
        self.details_panel = widgets.details_panel
        self.details_heading = widgets.details_heading
        self.accounts_splitter = widgets.accounts_splitter

    def _connect_account_action_signals(self) -> None:
        """Connect account management actions and selection changes."""
        self.new_account_button.clicked.connect(
            self._enter_new_account_mode
        )
        self.account_form.add_button.clicked.connect(
            self._handle_add_account
        )
        self.update_button.clicked.connect(
            self._handle_update_account
        )
        self.remove_button.clicked.connect(
            self._handle_remove_account
        )
        self.verify_button.clicked.connect(
            self._handle_verify_connection
        )
        self.account_list.itemSelectionChanged.connect(
            self._handle_account_selection_changed
        )

    def _connect_verification_signals(self) -> None:
        """Connect provider verification results and lifecycle signals."""
        if self._verification_controller is not None:
            self._verification_controller.result_ready.connect(
                self._notify_wordpress_verification_result
            )
            self._verification_controller.error_occurred.connect(
                self._notify_wordpress_verification_error
            )
            self._verification_controller.finished.connect(
                self._handle_wordpress_verification_finished
            )

        if self._facebook_verification_controller is not None:
            controller = self._facebook_verification_controller
            controller.result_ready.connect(
                self._notify_facebook_verification_result
            )
            controller.error_occurred.connect(
                self._notify_facebook_verification_error
            )
            controller.finished.connect(
                self._handle_facebook_verification_finished
            )

        if self._instagram_verification_controller is not None:
            controller = self._instagram_verification_controller
            controller.result_ready.connect(
                self._notify_instagram_verification_result
            )
            controller.error_occurred.connect(
                self._notify_instagram_verification_error
            )
            controller.finished.connect(
                self._handle_instagram_verification_finished
            )

    def _connect_facebook_discovery_signals(self) -> None:
        """Connect Facebook discovery requests and outcomes."""
        self.account_form.facebook_discovery_requested.connect(
            self._handle_facebook_discovery_requested
        )
        self.account_form.destination_input.currentIndexChanged.connect(
            self._invalidate_facebook_discovery
        )

        if self._facebook_discovery_controller is not None:
            self._facebook_discovery_controller.result_ready.connect(
                self._handle_facebook_pages_discovered
            )
            self._facebook_discovery_controller.error_occurred.connect(
                self._handle_facebook_discovery_error
            )
            self._facebook_discovery_controller.finished.connect(
                self._handle_facebook_discovery_finished
            )

    def _connect_instagram_discovery_signals(self) -> None:
        """Connect Instagram discovery requests and outcomes."""
        self.account_form.instagram_discovery_requested.connect(
            self._handle_instagram_discovery_requested
        )

        self.account_form.destination_input.currentIndexChanged.connect(
            self._invalidate_instagram_discovery
        )

        controller = self._instagram_discovery_controller

        if controller is not None:
            controller.result_ready.connect(
                self._handle_instagram_accounts_discovered
            )

            controller.error_occurred.connect(
                self._handle_instagram_discovery_error
            )

            controller.finished.connect(
                self._handle_instagram_discovery_finished
            )

    def _invalidate_instagram_discovery(self, *_args) -> None:
        """Invalidate results from an earlier form context."""
        self._instagram_discovery.invalidate_discovery()

    @Slot(str)
    def _handle_instagram_discovery_requested(
        self,
        user_access_token: str,
    ) -> None:
        self._instagram_discovery.handle_discovery_requested(
            user_access_token
        )

    @Slot(object)
    def _handle_instagram_accounts_discovered(
        self,
        accounts: list[DiscoveredInstagramAccount],
    ) -> None:
        self._instagram_discovery.handle_accounts_discovered(
            accounts
        )

    @Slot(str)
    def _handle_instagram_discovery_error(
        self,
        message: str,
    ) -> None:
        self._instagram_discovery.handle_discovery_error(
            message
        )

    @Slot()
    def _handle_instagram_discovery_finished(self) -> None:
        self._instagram_discovery.handle_discovery_finished()

    def _initialize_provider_controllers(
        self,
        *,
        wordpress_connection_verifier: ConnectionVerifier | None,
        facebook_connection_verifier: ConnectionVerifier | None,
        instagram_connection_verifier: ConnectionVerifier | None,
        facebook_page_discovery_service: FacebookPageDiscoveryService | None,
        instagram_account_discovery_service: (
                InstagramAccountDiscoveryService | None
        ),
    ) -> None:
        """Initialize page-owned provider background controllers."""
        self._verification_controller = (
            WordPressVerificationController(
                wordpress_connection_verifier,
                parent=self,
            )
            if wordpress_connection_verifier is not None
            else None
        )

        self._facebook_verification_controller = (
            FacebookVerificationController(
                facebook_connection_verifier,
                parent=self,
            )
            if facebook_connection_verifier is not None
            else None
        )

        self._instagram_verification_controller = (
            InstagramVerificationController(
                instagram_connection_verifier,
                parent=self,
            )
            if instagram_connection_verifier is not None
            else None
        )

        self._facebook_discovery_controller = (
            FacebookPageDiscoveryController(
                facebook_page_discovery_service,
                parent=self,
            )
            if facebook_page_discovery_service is not None
            else None
        )

        self._instagram_discovery_controller = (
            InstagramAccountDiscoveryController(
                instagram_account_discovery_service,
                parent=self,
            )
            if instagram_account_discovery_service is not None
            else None
        )

    def _initialize_account_workflows(self) -> None:
        """Initialize account widgets and management workflows."""
        self.account_form = AccountForm(self)
        self.account_list = AccountList(self)
        self.account_status = AccountStatus(self)
        self._operations = AccountOperationsCoordinator(
            account_form=self.account_form,
            account_list=self.account_list,
            account_status=self.account_status,
            refresh_accounts=lambda: self._refresh_accounts(),
            accounts_changed=self.accounts_changed.emit,
            notify=self.notification_requested.emit,
            add_account=lambda: self._add_account,
            list_accounts=lambda: self._list_accounts,
            remove_account=lambda: self._remove_account,
            update_account=lambda: self._update_account,
            save_wordpress_credentials=lambda: self._save_wordpress_credentials,
            save_facebook_credentials=lambda: self._save_facebook_credentials,
            save_instagram_credentials=lambda: self._save_instagram_credentials,
            delete_wordpress_credentials=lambda: self._delete_wordpress_credentials,
            delete_facebook_credentials=lambda: self._delete_facebook_credentials,
            delete_instagram_credentials=lambda: self._delete_instagram_credentials,
            get_facebook_credentials=lambda: self._get_facebook_credentials,
            remove_account_with_credential_cleanup=lambda: self._remove_account_with_credential_cleanup,
            update_account_with_credential_cleanup=lambda: self._update_account_with_credential_cleanup,
            update_instagram_account_identity=(
                lambda: self._update_instagram_account_identity
            ),
        )
        self._facebook_discovery = FacebookDiscoveryCoordinator(
            account_list=self.account_list,
            account_form=self.account_form,
            account_status=self.account_status,
            controller=self._facebook_discovery_controller,
            notify=self.notification_requested.emit,
        )

        self._instagram_discovery = InstagramDiscoveryCoordinator(
            account_list=self.account_list,
            account_form=self.account_form,
            account_status=self.account_status,
            controller=self._instagram_discovery_controller,
            notify=self.notification_requested.emit,
        )

    def _initialize_action_buttons(self) -> None:
        """Create account action buttons in their initial state."""
        self.update_button = QPushButton("Save changes", self)
        set_button_icon(self.update_button, "save")
        self.update_button.setEnabled(False)

        self.remove_button = QPushButton("Remove account", self)
        set_button_icon(self.remove_button, "trash")
        self.remove_button.setEnabled(False)

        self.verify_button = QPushButton("Verify connection", self)
        set_button_icon(self.verify_button, "plug")
        self.verify_button.setEnabled(False)

    def _initialize_verification_workflow(self) -> None:
        """Compose the account verification workflow."""
        self._verification = VerificationCoordinator(
            account_list=self.account_list,
            account_status=self.account_status,
            list_accounts=self._list_accounts,
            verify_button=self.verify_button,
            wordpress_controller=lambda: self._verification_controller,
            facebook_controller=lambda: self._facebook_verification_controller,
            instagram_controller=lambda: self._instagram_verification_controller,
            notify=self.notification_requested.emit,
            finished=self.verification_finished.emit,
            update_buttons=lambda: self._update_account_buttons(),
            page_is_running=lambda: self.verification_is_running,
            credential_revision_provider=self._credential_revision_provider,
        )


    @property
    def _facebook_discovery_context(self) -> tuple | None:
        return self._facebook_discovery.discovery_context

    @_facebook_discovery_context.setter
    def _facebook_discovery_context(self, value: tuple | None) -> None:
        self._facebook_discovery.discovery_context = value

    @property
    def _facebook_discovery_generation(self) -> int:
        return self._facebook_discovery.discovery_generation

    @_facebook_discovery_generation.setter
    def _facebook_discovery_generation(self, value: int) -> None:
        self._facebook_discovery.discovery_generation = value

    def _current_facebook_discovery_context(self) -> tuple:
        """Identify the account and form context for discovery."""
        return self._facebook_discovery.current_discovery_context()

    def _invalidate_facebook_discovery(self, *_args) -> None:
        """Invalidate results from an earlier form context."""
        return self._facebook_discovery.invalidate_discovery(*_args)


    def _handle_facebook_discovery_requested(
        self,
        user_access_token: str,
    ) -> None:
        """Start Facebook Page discovery outside the UI thread."""
        return self._facebook_discovery.handle_discovery_requested(user_access_token)

    def _handle_facebook_pages_discovered(self, pages: list) -> None:
        """Display Pages only for the originating form context."""
        return self._facebook_discovery.handle_pages_discovered(pages)

    def _handle_facebook_discovery_error(self, message: str) -> None:
        """Report errors only for the originating form context."""
        return self._facebook_discovery.handle_discovery_error(message)

    def _handle_facebook_discovery_finished(self) -> None:
        """Clear request context and restore discovery controls."""
        return self._facebook_discovery.handle_discovery_finished()

    def _enter_new_account_mode(self) -> None:
        """Show a blank form for creating an account."""
        self._invalidate_facebook_discovery()
        self.account_list.clearSelection()
        self.account_list.setCurrentRow(-1)
        self.account_form.clear()
        self._invalidate_instagram_discovery()

        self.details_heading.setText("New account")
        self.account_form.add_button.setVisible(True)
        self.update_button.setVisible(False)
        self.remove_button.setVisible(False)
        self.verify_button.setVisible(False)

        self._update_account_buttons()

    def _enter_edit_account_mode(self) -> None:
        """Show the selected account and its available actions."""
        self._invalidate_facebook_discovery()
        account = self.account_list.selected_account()

        if account is None:
            self._enter_new_account_mode()
            return

        self.details_heading.setText("Edit account")
        self.account_form.add_button.setVisible(False)
        self.update_button.setVisible(True)
        self.remove_button.setVisible(True)
        self.verify_button.setVisible(True)

        self._load_selected_account()
        self._invalidate_instagram_discovery()
        self._update_account_buttons()

    def _handle_account_selection_changed(self) -> None:
        """Switch modes when the account selection changes."""
        self._verification.reconcile_displayed_verification_selection()

        if self.account_list.selected_account() is None:
            self._enter_new_account_mode()
        else:
            self._enter_edit_account_mode()

    def _save_selected_facebook_page_token(
        self,
        account: Account,
    ) -> None:
        """Store a selected Facebook Page token securely."""
        return self._operations.save_selected_facebook_page_token(account)

    def _save_instagram_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save a supplied Instagram token securely."""
        return self._operations.save_instagram_access_token(account, access_token)

    def _handle_add_account(self) -> None:
        """Add an account and then save its WordPress credentials."""
        return self._operations.handle_add_account()

    def _handle_update_account(self) -> None:
        """Update an account and manage its WordPress credentials."""
        return self._operations.handle_update_account()

    def _handle_remove_account(self) -> None:
        """Remove the selected account and clean up WordPress credentials."""
        return self._operations.handle_remove_account()

    @property
    def _active_verification_account_id(self):
        return self._verification.active_verification_account_id

    @_active_verification_account_id.setter
    def _active_verification_account_id(self, value) -> None:
        self._verification.active_verification_account_id = value

    @property
    def _active_verification_destination(self) -> PublishingDestination | None:
        return self._verification.active_verification_destination

    @_active_verification_destination.setter
    def _active_verification_destination(self, value: PublishingDestination | None) -> None:
        self._verification.active_verification_destination = value

    @property
    def _active_verification_account(self) -> Account | None:
        return self._verification.active_verification_account

    @_active_verification_account.setter
    def _active_verification_account(self, value: Account | None) -> None:
        self._verification.active_verification_account = value

    def _notify_wordpress_verification_error(
        self,
        _message: str,
    ) -> None:
        """Publish a safe notification for a WordPress verification error."""
        return self._verification.notify_wordpress_verification_error(_message)

    def _notify_wordpress_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a WordPress verification outcome."""
        return self._verification.notify_wordpress_verification_result(result)

    def _notify_facebook_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish a Facebook verification result."""
        return self._verification.notify_facebook_verification_result(result)

    def _notify_facebook_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        return self._verification.notify_facebook_verification_error(_message)

    def _notify_instagram_verification_result(
        self,
        result: ConnectionResult,
    ) -> None:
        """Display and publish an Instagram verification result."""
        return self._verification.notify_instagram_verification_result(result)

    def _notify_instagram_verification_error(
            self,
            _message: str,
    ) -> None:
        """Display a worker error and publish a safe notification."""
        return self._verification.notify_instagram_verification_error(_message)

    def _active_verification_account_exists(
            self,
            destination: PublishingDestination | None = None,
    ) -> bool:
        """Validate the original verification account and configuration."""
        return self._verification.active_verification_account_exists(destination)

    def _active_verification_account_is_selected(self) -> bool:
        """Check whether the original verification account is selected."""
        return self._verification.active_verification_account_is_selected()

    def _handle_wordpress_verification_finished(self) -> None:
        """Complete verification originating from WordPress."""
        return self._verification.handle_wordpress_verification_finished()

    def _handle_facebook_verification_finished(self) -> None:
        """Complete verification originating from Facebook."""
        return self._verification.handle_facebook_verification_finished()

    def _handle_instagram_verification_finished(self) -> None:
        """Complete verification originating from Instagram."""
        return self._verification.handle_instagram_verification_finished()

    def _handle_verification_finished(
            self,
            destination: PublishingDestination,
    ) -> None:
        """Clear context only for the originating verification provider."""
        return self._verification.handle_verification_finished(destination)

    def _handle_verify_connection(self) -> None:
        """Start verification of the selected publishing account."""
        return self._verification.handle_verify_connection()

    def _load_selected_account(self) -> None:
        """Load the selected account and its saved credentials."""
        account = self.account_list.selected_account()

        if account is None:
            self.account_form.clear()
            return

        self.account_form.set_account(account)
        if account.destination == PublishingDestination.FACEBOOK:
            self._load_facebook_user_token(account)
            return

        if account.destination == PublishingDestination.INSTAGRAM:
            generation = self.account_form.instagram_token_generation

            self._load_instagram_user_token(account)

            if (
                    generation
                    == self.account_form.instagram_token_generation
            ):
                self._load_instagram_access_token(account)

            return

        if (
                account.destination != PublishingDestination.WORDPRESS
                or self._get_wordpress_credentials is None
        ):
            return

        try:
            password = self._get_wordpress_credentials.execute(account)
        except CredentialStorageError:
            self.account_status.show_error()
            return

        if password is not None:
            self.account_form.wordpress_application_password_input.setText(
                password
            )

    def _load_facebook_user_token(
            self,
            account: Account,
    ) -> None:
        """Restore the saved Facebook User access token."""
        credential_reader = self._get_facebook_credentials

        if credential_reader is None:
            return

        context = self._current_facebook_discovery_context()

        try:
            token = credential_reader.get_user_access_token(
                account
            )

        except CredentialStorageError:
            if (
                    context == self._current_facebook_discovery_context()
                    and self.account_list.selected_account() == account
            ):
                self.account_status.show_warning(
                    "The saved Facebook User access token "
                    "could not be retrieved."
                )
            return

        if (
                context != self._current_facebook_discovery_context()
                or self.account_list.selected_account() != account
                or self.account_form.selected_destination()
                != PublishingDestination.FACEBOOK
                or self.account_form.facebook_user_token_input.text()
        ):
            return

        self.account_form.restore_facebook_user_access_token(
            token or ""
        )

    def _instagram_user_token_load_is_current(
        self,
        account: Account,
        generation: int,
    ) -> bool:
        """Confirm the original discovery credential context."""
        return (
            self.account_list.selected_account() == account
            and self.account_form.selected_destination()
            == PublishingDestination.INSTAGRAM
            and self.account_form.instagram_discovery_generation
            == generation
            and not self.account_form.instagram_user_token_input.text()
        )

    def _load_instagram_user_token(
        self,
        account: Account,
    ) -> None:
        """Restore the saved Instagram discovery User token."""
        credential_reader = self._get_instagram_credentials

        if credential_reader is None:
            return

        generation = self.account_form.instagram_discovery_generation

        if not self._instagram_user_token_load_is_current(
            account,
            generation,
        ):
            return

        try:
            token = credential_reader.get_user_access_token(account)

        except CredentialStorageError:
            if self._instagram_user_token_load_is_current(
                account,
                generation,
            ):
                self.account_status.show_warning(
                    "The saved Instagram User access token "
                    "could not be retrieved."
                )

            return

        if not self._instagram_user_token_load_is_current(
            account,
            generation,
        ):
            return

        self.account_form.restore_instagram_user_access_token(
            token or ""
        )

    def _instagram_token_load_is_current(
        self,
        account: Account,
        generation: int,
    ) -> bool:
        """Check that the original Instagram credential context is current."""
        return (
            self.account_list.selected_account() == account
            and self.account_form.selected_destination()
            == PublishingDestination.INSTAGRAM
            and self.account_form.instagram_token_generation == generation
            and not self.account_form.instagram_access_token_input.text()
        )

    def _load_instagram_access_token(
        self,
        account: Account,
    ) -> None:
        """Restore the saved Instagram access token securely."""
        credential_reader = self._get_instagram_credentials
        config = account.instagram_config

        if (
            credential_reader is None
            or config is None
            or not config.is_complete()
        ):
            return

        generation = self.account_form.instagram_token_generation

        try:
            token = credential_reader.execute(account)

        except CredentialStorageError:
            if self._instagram_token_load_is_current(
                account,
                generation,
            ):
                self.account_status.show_warning(
                    "The saved Instagram access token "
                    "could not be retrieved."
                )

            return

        if not self._instagram_token_load_is_current(
            account,
            generation,
        ):
            return

        self.account_form.restore_instagram_access_token(
            token or ""
        )

    def _update_account_buttons(self) -> None:
        """Synchronize account action buttons with selection."""
        account = self.account_list.selected_account()
        has_selection = account is not None

        self.update_button.setEnabled(has_selection)
        self.remove_button.setEnabled(has_selection)

        can_verify = (
            account is not None
            and self._verification.can_verify(account.destination)
        )

        self.verify_button.setEnabled(
            can_verify and not self.verification_is_running
        )

    def _refresh_accounts(self) -> None:
        """Refresh accounts and return to New account mode."""
        self.account_list.set_accounts(
            self._list_accounts.execute()
        )
        self._enter_new_account_mode()

    @property
    def verification_is_running(self) -> bool:
        """Report whether any connection verification is active."""
        return self._verification.verification_is_running

    @Slot(str, object)
    def _handle_credential_revision_changed(
        self,
        key: str,
        revision: int,
    ) -> None:
        """Forward credential revision events to verification."""
        self._verification.handle_credential_revision_changed(
            key,
            revision,
        )

    def shutdown(self) -> None:
        """Safely finish active account background operations."""
        if self._credential_revision_bridge is not None:
            self._credential_revision_bridge.close()

        if self._verification_controller is not None:
            self._verification_controller.shutdown()

        if self._facebook_verification_controller is not None:
            self._facebook_verification_controller.shutdown()

        if self._instagram_verification_controller is not None:
            self._instagram_verification_controller.shutdown()

        if self._facebook_discovery_controller is not None:
            self._facebook_discovery_controller.shutdown()

        self._invalidate_instagram_discovery()

        if self._instagram_discovery_controller is not None:
            self._instagram_discovery_controller.shutdown()

    def closeEvent(self, event) -> None:
        """Finish active verification before closing the page."""
        self.shutdown()
        super().closeEvent(event)
