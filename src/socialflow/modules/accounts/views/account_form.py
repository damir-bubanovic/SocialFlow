from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QWidget,
)
from PySide6.QtCore import Signal

from socialflow.ui.widgets import (
    FieldHelpLabel,
    PasswordVisibilityButton,
    SensitiveTextCopyButton,
)
from socialflow.modules.accounts.views.account_field_help import (
    ACCOUNT_NAME_HELP,
    PLATFORM_HELP,
    FACEBOOK_USER_TOKEN_HELP,
    FACEBOOK_PAGE_SELECTOR_HELP,
    FACEBOOK_PAGE_ID_HELP,
    FACEBOOK_PAGE_NAME_HELP,
    INSTAGRAM_USER_ID_HELP,
    INSTAGRAM_USERNAME_HELP,
    INSTAGRAM_ACCESS_TOKEN_HELP,
    INSTAGRAM_DISCOVERY_USER_TOKEN_HELP,
    INSTAGRAM_ACCOUNT_SELECTOR_HELP,
    WORDPRESS_SITE_URL_HELP,
    WORDPRESS_USERNAME_HELP,
    WORDPRESS_PASSWORD_HELP,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.facebook_page_config import (
    FacebookPageConfig,
)
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.models.wordpress_connection_config import (
    WordPressConnectionConfig,
)
from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.modules.facebook.models.discovered_facebook_page import (
    DiscoveredFacebookPage,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)
from socialflow.ui.icons import set_button_icon


class AccountForm(QWidget):
    """Form for entering a publishing account."""
    facebook_discovery_requested = Signal(str)
    instagram_discovery_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("Account name")

        self.destination_input = QComboBox(self)
        self.destination_input.addItem("Select platform...", None)
        self._add_destination(PublishingDestination.FACEBOOK)
        self._add_destination(PublishingDestination.INSTAGRAM)
        self._add_destination(PublishingDestination.WORDPRESS)

        self.facebook_page_id_input = QLineEdit(self)
        self.facebook_page_id_input.setPlaceholderText(
            "Facebook Page ID"
        )

        self.facebook_page_name_input = QLineEdit(self)
        self.facebook_page_name_input.setPlaceholderText(
            "Facebook Page name"
        )
        self.facebook_user_token_input = QLineEdit(self)
        self.facebook_user_token_input.setPlaceholderText(
            "Facebook user access token"
        )
        self.facebook_user_token_visibility_button = PasswordVisibilityButton(
            self.facebook_user_token_input,
            self,
            secret_name="access token",
        )
        self.facebook_user_token_copy_button = SensitiveTextCopyButton(
            self.facebook_user_token_visibility_button,
            self,
        )

        self.facebook_user_token_layout = QHBoxLayout()
        self.facebook_user_token_layout.setContentsMargins(0, 0, 0, 0)
        self.facebook_user_token_layout.setSpacing(6)

        self.facebook_user_token_layout.addWidget(
            self.facebook_user_token_input
        )
        self.facebook_user_token_layout.addWidget(
            self.facebook_user_token_visibility_button
        )
        self.facebook_user_token_layout.addWidget(
            self.facebook_user_token_copy_button
        )

        self.facebook_discover_button = QPushButton(
            "Discover Pages", self
        )
        set_button_icon(self.facebook_discover_button, "search")
        self.facebook_discover_button.clicked.connect(
            self._request_facebook_discovery
        )

        self.facebook_page_selector = QComboBox(self)
        self.facebook_page_selector.addItem(
            "Select discovered Page...", None
        )
        self.facebook_page_selector.setEnabled(False)
        self.facebook_page_selector.currentIndexChanged.connect(
            self._select_discovered_facebook_page
        )

        self._discovered_facebook_pages: list[
            DiscoveredFacebookPage
        ] = []
        self._selected_facebook_page_token = ""
        self._selected_facebook_page_id = ""

        self.facebook_page_id_input.textChanged.connect(
            self._invalidate_facebook_page_token
        )

        self.instagram_user_id_input = QLineEdit(self)
        self.instagram_user_id_input.setPlaceholderText(
            "Instagram User ID"
        )

        self.instagram_username_input = QLineEdit(self)
        self.instagram_username_input.setPlaceholderText(
            "Instagram username"
        )

        self.instagram_access_token_input = QLineEdit(self)
        self.instagram_access_token_input.setPlaceholderText(
            "Instagram access token"
        )
        self.instagram_access_token_visibility_button = (
            PasswordVisibilityButton(
                self.instagram_access_token_input,
                self,
                secret_name="access token",
            )
        )

        self.instagram_access_token_copy_button = SensitiveTextCopyButton(
            self.instagram_access_token_visibility_button,
            self,
        )

        self.instagram_access_token_layout = QHBoxLayout()
        self.instagram_access_token_layout.setContentsMargins(0, 0, 0, 0)
        self.instagram_access_token_layout.setSpacing(6)

        self.instagram_access_token_layout.addWidget(
            self.instagram_access_token_input
        )
        self.instagram_access_token_layout.addWidget(
            self.instagram_access_token_visibility_button
        )
        self.instagram_access_token_layout.addWidget(
            self.instagram_access_token_copy_button
        )

        self._instagram_token_generation = 0
        self._restored_instagram_user_id: str | None = None
        self._discovered_instagram_user_id: str | None = None
        self._applying_instagram_discovery = False

        self._instagram_discovery_generation = 0
        self._instagram_discovery_running = False
        self._instagram_user_token_restored = False
        self._saved_instagram_config: InstagramAccountConfig | None = None

        self._discovered_instagram_accounts: list[
            DiscoveredInstagramAccount
        ] = []

        self._setup_instagram_discovery_fields()

        self.instagram_access_token_input.textChanged.connect(
            self._handle_instagram_token_changed
        )
        self.instagram_user_id_input.textChanged.connect(
            self._handle_instagram_user_id_changed
        )
        self.instagram_username_input.textChanged.connect(
            self._update_instagram_account_selector_label
        )

        self.wordpress_site_url_input = QLineEdit(self)
        self.wordpress_site_url_input.setPlaceholderText(
            "https://example.com"
        )

        self.wordpress_username_input = QLineEdit(self)
        self.wordpress_username_input.setPlaceholderText(
            "WordPress username"
        )

        self.wordpress_application_password_input = QLineEdit(self)
        self.wordpress_application_password_input.setPlaceholderText(
            "WordPress application password"
        )
        self.password_visibility_button = PasswordVisibilityButton(
            self.wordpress_application_password_input,
            self,
        )

        self.wordpress_password_layout = QHBoxLayout()
        self.wordpress_password_layout.setContentsMargins(0, 0, 0, 0)
        self.wordpress_password_layout.setSpacing(6)

        self.wordpress_password_layout.addWidget(
            self.wordpress_application_password_input
        )
        self.wordpress_password_layout.addWidget(
            self.password_visibility_button
        )

        self.add_button = QPushButton("Create account", self)
        set_button_icon(self.add_button, "user-plus")

        layout = QFormLayout()

        self.name_label = FieldHelpLabel(
            "Name",
            ACCOUNT_NAME_HELP,
            self,
        )
        self.platform_label = FieldHelpLabel(
            "Platform",
            PLATFORM_HELP,
            self,
        )

        self.name_label.label.setBuddy(self.name_input)
        self.platform_label.label.setBuddy(self.destination_input)

        layout.addRow(self.name_label, self.name_input)
        layout.addRow(self.platform_label, self.destination_input)

        self.facebook_page_id_label = FieldHelpLabel(
            "Page ID",
            FACEBOOK_PAGE_ID_HELP,
            self,
        )

        self.facebook_page_name_label = FieldHelpLabel(
            "Page name",
            FACEBOOK_PAGE_NAME_HELP,
            self,
        )

        self.facebook_user_token_label = FieldHelpLabel(
            "User access token",
            FACEBOOK_USER_TOKEN_HELP,
            self,
        )

        self.facebook_page_selector_label = FieldHelpLabel(
            "Page selection",
            FACEBOOK_PAGE_SELECTOR_HELP,
            self,
        )

        self.facebook_page_id_label.label.setBuddy(
            self.facebook_page_id_input
        )

        self.facebook_page_name_label.label.setBuddy(
            self.facebook_page_name_input
        )

        self.facebook_user_token_label.label.setBuddy(
            self.facebook_user_token_input
        )

        self.facebook_page_selector_label.label.setBuddy(
            self.facebook_page_selector
        )

        layout.addRow(
            self.facebook_user_token_label,
            self.facebook_user_token_layout,
        )
        layout.addRow(self.facebook_discover_button)
        layout.addRow(
            self.facebook_page_selector_label,
            self.facebook_page_selector,
        )

        layout.addRow(
            self.facebook_page_id_label,
            self.facebook_page_id_input,
        )
        layout.addRow(
            self.facebook_page_name_label,
            self.facebook_page_name_input,
        )

        self.instagram_user_id_label = FieldHelpLabel(
            "Instagram User ID",
            INSTAGRAM_USER_ID_HELP,
            self,
        )

        self.instagram_username_label = FieldHelpLabel(
            "Instagram username",
            INSTAGRAM_USERNAME_HELP,
            self,
        )

        self.instagram_access_token_label = FieldHelpLabel(
            "Access token",
            INSTAGRAM_ACCESS_TOKEN_HELP,
            self,
        )

        self.instagram_user_id_label.label.setBuddy(
            self.instagram_user_id_input
        )

        self.instagram_username_label.label.setBuddy(
            self.instagram_username_input
        )

        self.instagram_access_token_label.label.setBuddy(
            self.instagram_access_token_input
        )

        layout.addRow(
            self.instagram_user_token_label,
            self.instagram_user_token_layout,
        )

        layout.addRow(self.instagram_discover_button)

        layout.addRow(
            self.instagram_account_selector_label,
            self.instagram_account_selector,
        )

        layout.addRow(
            self.instagram_user_id_label,
            self.instagram_user_id_input,
        )
        layout.addRow(
            self.instagram_username_label,
            self.instagram_username_input,
        )
        layout.addRow(
            self.instagram_access_token_label,
            self.instagram_access_token_layout,
        )

        self.wordpress_site_url_label = FieldHelpLabel(
            "Site URL",
            WORDPRESS_SITE_URL_HELP,
            self,
        )

        self.wordpress_username_label = FieldHelpLabel(
            "Username",
            WORDPRESS_USERNAME_HELP,
            self,
        )

        self.wordpress_password_label = FieldHelpLabel(
            "Application password",
            WORDPRESS_PASSWORD_HELP,
            self,
        )

        self.wordpress_site_url_label.label.setBuddy(
            self.wordpress_site_url_input
        )

        self.wordpress_username_label.label.setBuddy(
            self.wordpress_username_input
        )

        self.wordpress_password_label.label.setBuddy(
            self.wordpress_application_password_input
        )

        layout.addRow(
            self.wordpress_site_url_label,
            self.wordpress_site_url_input,
        )
        layout.addRow(
            self.wordpress_username_label,
            self.wordpress_username_input,
        )
        layout.addRow(
            self.wordpress_password_label,
            self.wordpress_password_layout,
        )
        layout.addRow(self.add_button)

        self.setLayout(layout)

        self.destination_input.currentIndexChanged.connect(
            self._update_platform_fields
        )
        self._update_platform_fields()

    def account(self) -> Account:
        """Return the account represented by the form."""
        destination = self.selected_destination()

        return Account(
            name=self.name_input.text(),
            destination=destination,
            wordpress_config=(
                self.wordpress_connection_config()
                if destination == PublishingDestination.WORDPRESS
                else None
            ),
            facebook_config=(
                self.facebook_page_config()
                if destination == PublishingDestination.FACEBOOK
                else None
            ),
            instagram_config=(
                self.instagram_account_config()
                if destination == PublishingDestination.INSTAGRAM
                else None
            ),
        )

    def selected_destination(self) -> PublishingDestination | None:
        """Return the selected platform, or None if not selected."""
        value = self.destination_input.currentData()

        if value is None:
            return None

        return PublishingDestination(value)

    def _add_destination(
        self,
        destination: PublishingDestination,
    ) -> None:
        """Add a publishing destination to the selector."""
        self.destination_input.addItem(
            destination.display_name,
            destination,
        )

    def set_account(self, account: Account) -> None:
        """Populate the form with an existing account."""
        self._saved_instagram_config = None
        self.clear_discovered_facebook_pages()
        self._reset_facebook_user_token()
        self.set_facebook_discovery_running(False)
        self._reset_instagram_discovery()

        self.name_input.setText(account.name)

        index = self.destination_input.findData(
            account.destination
        )

        if index >= 0:
            self.destination_input.setCurrentIndex(index)

        # Clear settings from the previously selected account.
        self.wordpress_site_url_input.clear()
        self.wordpress_username_input.clear()
        self.facebook_page_id_input.clear()
        self.facebook_page_name_input.clear()
        self.instagram_user_id_input.clear()
        self.instagram_username_input.clear()
        self._reset_instagram_access_token()

        if (
                account.destination == PublishingDestination.FACEBOOK
                and account.facebook_config is not None
        ):
            self.facebook_page_id_input.setText(
                account.facebook_config.page_id
            )
            self.facebook_page_name_input.setText(
                account.facebook_config.page_name
            )

            if account.facebook_config.is_complete():
                display_name = (
                        account.facebook_config.page_name.strip()
                        or account.facebook_config.page_id.strip()
                )

                self.facebook_page_selector.setItemText(
                    0,
                    f"Saved: {display_name}",
                )

        if (
            account.destination == PublishingDestination.INSTAGRAM
            and account.instagram_config is not None
        ):
            self.instagram_user_id_input.setText(
                account.instagram_config.instagram_user_id
            )
            self.instagram_username_input.setText(
                account.instagram_config.username
            )

            self._saved_instagram_config = (
                account.instagram_config.normalized()
            )
            self._update_instagram_account_selector_label()

        # Restore saved WordPress connection settings.
        if (
                account.destination == PublishingDestination.WORDPRESS
                and account.wordpress_config is not None
        ):
            self.wordpress_site_url_input.setText(
                account.wordpress_config.site_url
            )
            self.wordpress_username_input.setText(
                account.wordpress_config.username
            )

        # Never retain a password when switching accounts.
        self.wordpress_application_password_input.clear()
        self.password_visibility_button.reset_visibility()

    def clear(self) -> None:
        """Reset the account form."""
        self._saved_instagram_config = None
        self.clear_discovered_facebook_pages()
        self._reset_facebook_user_token()
        self.set_facebook_discovery_running(False)
        self._reset_instagram_discovery()

        self.name_input.clear()
        self.destination_input.setCurrentIndex(0)

        self.wordpress_site_url_input.clear()
        self.wordpress_username_input.clear()
        self.facebook_page_id_input.clear()
        self.facebook_page_name_input.clear()
        self.instagram_user_id_input.clear()
        self.instagram_username_input.clear()
        self._reset_instagram_access_token()
        self.wordpress_application_password_input.clear()
        self.wordpress_application_password_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )
        self.password_visibility_button.reset_visibility()

    def _update_platform_fields(self) -> None:
        """Show fields for the selected publishing platform."""
        is_facebook = (
                self.selected_destination()
                == PublishingDestination.FACEBOOK
        )

        if not is_facebook:
            self._reset_facebook_user_token()
            self.clear_discovered_facebook_pages()

        for widget in (
                self.facebook_user_token_label,
                self.facebook_user_token_input,
                self.facebook_user_token_visibility_button,
                self.facebook_user_token_copy_button,
                self.facebook_discover_button,
                self.facebook_page_selector_label,
                self.facebook_page_selector,
                self.facebook_page_id_label,
                self.facebook_page_id_input,
                self.facebook_page_name_label,
                self.facebook_page_name_input,
        ):
            widget.setVisible(is_facebook)

        self._update_instagram_fields()
        self._update_wordpress_fields()

    def _update_instagram_fields(self) -> None:
        """Show Instagram fields only for Instagram accounts."""
        is_instagram = (
            self.selected_destination()
            == PublishingDestination.INSTAGRAM
        )

        if not is_instagram:
            self._saved_instagram_config = None
            self._reset_instagram_access_token()
            self._reset_instagram_discovery()

        for widget in (
            self.instagram_user_token_label,
            self.instagram_user_token_input,
            self.instagram_user_token_visibility_button,
            self.instagram_user_token_copy_button,
            self.instagram_discover_button,
            self.instagram_account_selector_label,
            self.instagram_account_selector,
            self.instagram_user_id_label,
            self.instagram_user_id_input,
            self.instagram_username_label,
            self.instagram_username_input,
            self.instagram_access_token_label,
            self.instagram_access_token_input,
            self.instagram_access_token_visibility_button,
            self.instagram_access_token_copy_button,
        ):
            widget.setVisible(is_instagram)

    def _update_wordpress_fields(self) -> None:
        """Show WordPress-specific fields only for WordPress accounts."""
        is_wordpress = (
                self.selected_destination()
                == PublishingDestination.WORDPRESS
        )

        if not is_wordpress:
            self.password_visibility_button.reset_visibility()

        for widget in (
                self.wordpress_site_url_label,
                self.wordpress_site_url_input,
                self.wordpress_username_label,
                self.wordpress_username_input,
                self.wordpress_password_label,
                self.wordpress_application_password_input,
                self.password_visibility_button,
        ):
            widget.setVisible(is_wordpress)

    def instagram_account_config(self) -> InstagramAccountConfig:
        """Return normalized, non-secret Instagram settings."""
        return InstagramAccountConfig(
            instagram_user_id=self.instagram_user_id_input.text(),
            username=self.instagram_username_input.text(),
        ).normalized()

    def instagram_access_token(self) -> str:
        """Return the access token entered in the form."""
        return self.instagram_access_token_input.text()

    @property
    def instagram_token_generation(self) -> int:
        """Identify the current Instagram credential form context."""
        return self._instagram_token_generation

    def _handle_instagram_token_changed(self, _text: str) -> None:
        """Treat changed input as a new credential."""
        self._instagram_token_generation += 1
        self._restored_instagram_user_id = None
        self._discovered_instagram_user_id = None

        if not self._applying_instagram_discovery:
            self._reset_instagram_account_selection()

    def _handle_instagram_user_id_changed(self, user_id: str) -> None:
        """Discard an identity-bound token if its account ID changes."""
        self._instagram_token_generation += 1

        bound_user_id = (
                self._restored_instagram_user_id
                or self._discovered_instagram_user_id
        )

        if (
            bound_user_id is not None
            and user_id.strip() != bound_user_id
        ):
            self._reset_instagram_access_token()

        self._update_instagram_account_selector_label()

    def _reset_instagram_access_token(self) -> None:
        """Clear the displayed token and restore its masked state."""
        self._instagram_token_generation += 1
        self._restored_instagram_user_id = None
        self._discovered_instagram_user_id = None

        self.instagram_access_token_visibility_button.reset_visibility()
        self.instagram_access_token_input.clear()

        if not self._applying_instagram_discovery:
            self._reset_instagram_account_selection()

    def restore_instagram_access_token(self, access_token: str) -> None:
        """Display a saved token without treating it as a replacement."""
        self._reset_instagram_access_token()

        config = self.instagram_account_config()

        if (
                self.selected_destination() != PublishingDestination.INSTAGRAM
                or not config.is_complete()
                or not access_token.strip()
        ):
            return

        self.instagram_access_token_input.setText(access_token)
        self._restored_instagram_user_id = config.instagram_user_id

    def take_instagram_access_token(self) -> str:
        """Return only a supplied replacement and clear sensitive input."""
        token = (
            self.instagram_access_token()
            if self._restored_instagram_user_id is None
            else ""
        )

        self._reset_instagram_access_token()
        self._reset_instagram_discovery()

        return token

    def wordpress_connection_config(
        self,
    ) -> WordPressConnectionConfig:
        """Return normalized WordPress connection settings."""
        return WordPressConnectionConfig(
            site_url=self.wordpress_site_url_input.text(),
            username=self.wordpress_username_input.text(),
        ).normalized()

    def wordpress_application_password(self) -> str:
        """Return the application password entered by the user."""
        return self.wordpress_application_password_input.text()

    def facebook_user_access_token(self) -> str:
        """Return the User access token entered in the form."""
        return self.facebook_user_token_input.text().strip()

    def restore_facebook_user_access_token(
            self,
            access_token: str,
    ) -> None:
        """Restore a saved User token in its masked state."""
        self.facebook_user_token_visibility_button.reset_visibility()
        self.facebook_user_token_input.setText(access_token)

    def _reset_facebook_user_token(self) -> None:
        """Clear the displayed token and restore its masked state."""
        self.restore_facebook_user_access_token("")

    def _request_facebook_discovery(self) -> None:
        """Request Page discovery using the temporary user token."""
        token = self.facebook_user_token_input.text().strip()
        self.facebook_user_token_visibility_button.reset_visibility()

        if not token:
            return

        self.clear_discovered_facebook_pages()
        self.set_facebook_discovery_running(True)
        self.facebook_discovery_requested.emit(token)

    def set_facebook_discovery_running(self, running: bool) -> None:
        """Update discovery controls while the request is in progress."""
        enabled = not running

        self.facebook_discover_button.setEnabled(enabled)
        self.facebook_user_token_input.setEnabled(enabled)
        self.facebook_user_token_visibility_button.setEnabled(enabled)

    def set_discovered_facebook_pages(
        self,
        pages: list[DiscoveredFacebookPage],
    ) -> None:
        """Populate the discovered Facebook Pages dropdown."""
        self.clear_discovered_facebook_pages()

        self._discovered_facebook_pages = list(pages)

        for discovered in pages:
            self.facebook_page_selector.addItem(
                discovered.page.name,
                discovered.page.id,
            )

        self.facebook_page_selector.setEnabled(bool(pages))

    def _select_discovered_facebook_page(self, index: int) -> None:
        """Populate Page settings from the selected discovery result."""
        if index <= 0:
            self._selected_facebook_page_token = ""
            return

        page_index = index - 1
        if page_index >= len(self._discovered_facebook_pages):
            return

        discovered = self._discovered_facebook_pages[page_index]

        self._selected_facebook_page_id = discovered.page.id

        self.facebook_page_id_input.setText(discovered.page.id)
        self.facebook_page_name_input.setText(discovered.page.name)
        self._selected_facebook_page_token = discovered.access_token

    def _invalidate_facebook_page_token(self, page_id: str) -> None:
        """Discard the token if the Page ID no longer matches."""
        if page_id.strip() != self._selected_facebook_page_id:
            self._selected_facebook_page_token = ""

    def selected_facebook_page_token(self) -> str:
        """Return the selected Page token for secure storage."""
        return self._selected_facebook_page_token

    def clear_discovered_facebook_pages(self) -> None:
        """Discard discovered Pages and their temporary tokens."""
        self._selected_facebook_page_token = ""
        self._selected_facebook_page_id = ""
        self._discovered_facebook_pages.clear()

        self.facebook_page_selector.blockSignals(True)
        self.facebook_page_selector.clear()
        self.facebook_page_selector.addItem(
            "Select discovered Page...", None
        )
        self.facebook_page_selector.blockSignals(False)

        self.facebook_page_selector.setEnabled(False)


    def facebook_page_config(self) -> FacebookPageConfig:
        """Return normalized, non-secret Facebook Page settings."""
        return FacebookPageConfig(
            page_id=self.facebook_page_id_input.text(),
            page_name=self.facebook_page_name_input.text(),
        ).normalized()

    def _setup_instagram_discovery_fields(self) -> None:
        """Create Instagram account discovery controls."""
        self.instagram_user_token_input = QLineEdit(self)
        self.instagram_user_token_input.setPlaceholderText(
            "Meta User Access Token"
        )

        self.instagram_user_token_visibility_button = (
            PasswordVisibilityButton(
                self.instagram_user_token_input,
                self,
                secret_name="User access token",
            )
        )

        self.instagram_user_token_copy_button = (
            SensitiveTextCopyButton(
                self.instagram_user_token_visibility_button,
                self,
            )
        )

        self.instagram_user_token_layout = QHBoxLayout()
        self.instagram_user_token_layout.setContentsMargins(
            0, 0, 0, 0
        )
        self.instagram_user_token_layout.setSpacing(6)

        self.instagram_user_token_layout.addWidget(
            self.instagram_user_token_input
        )
        self.instagram_user_token_layout.addWidget(
            self.instagram_user_token_visibility_button
        )
        self.instagram_user_token_layout.addWidget(
            self.instagram_user_token_copy_button
        )

        self.instagram_discover_button = QPushButton(
            "Discover Accounts",
            self,
        )

        set_button_icon(
            self.instagram_discover_button,
            "search",
        )

        self.instagram_discover_button.clicked.connect(
            self._request_instagram_discovery
        )

        self.instagram_account_selector = QComboBox(self)

        self.instagram_account_selector.addItem(
            "Select discovered account...",
            None,
        )

        self.instagram_account_selector.setEnabled(False)

        self.instagram_account_selector.currentIndexChanged.connect(
            self._select_discovered_instagram_account
        )

        self.instagram_user_token_label = FieldHelpLabel(
            "User access token",
            INSTAGRAM_DISCOVERY_USER_TOKEN_HELP,
            self,
        )

        self.instagram_account_selector_label = FieldHelpLabel(
            "Account selection",
            INSTAGRAM_ACCOUNT_SELECTOR_HELP,
            self,
        )

        self.instagram_user_token_label.label.setBuddy(
            self.instagram_user_token_input
        )

        self.instagram_account_selector_label.label.setBuddy(
            self.instagram_account_selector
        )

        self.instagram_user_token_input.textChanged.connect(
            self._handle_instagram_user_token_changed
        )

    def instagram_user_access_token(self) -> str:
        """Return the Meta User token entered in the form."""
        return self.instagram_user_token_input.text().strip()

    def instagram_user_access_token_for_save(self) -> str:
        """Return only a newly supplied discovery credential."""
        if self._instagram_user_token_restored:
            return ""

        return self.instagram_user_access_token()

    def restore_instagram_user_access_token(
        self,
        access_token: str,
    ) -> None:
        """Restore the saved discovery token in its masked state."""
        if (
            self.selected_destination()
            != PublishingDestination.INSTAGRAM
        ):
            return

        self.instagram_user_token_visibility_button.reset_visibility()
        self.instagram_user_token_input.setText(access_token)

        self._instagram_user_token_restored = bool(
            access_token.strip()
        )

    @property
    def instagram_discovery_generation(self) -> int:
        """Identify the current Instagram discovery context."""
        return self._instagram_discovery_generation

    def _handle_instagram_user_token_changed(
            self,
            _text: str,
    ) -> None:
        """Invalidate results obtained with an earlier User token."""
        self._instagram_user_token_restored = False
        self._instagram_discovery_generation += 1

        if self._discovered_instagram_user_id is not None:
            self._reset_instagram_access_token()

        self.clear_discovered_instagram_accounts()

    def _request_instagram_discovery(self) -> None:
        """Request discovery using the temporary Meta User token."""
        if (
            self.selected_destination()
            != PublishingDestination.INSTAGRAM
            or self._instagram_discovery_running
        ):
            return

        token = self.instagram_user_token_input.text().strip()

        self.instagram_user_token_visibility_button.reset_visibility()

        if not token:
            return

        self._instagram_discovery_generation += 1
        self.clear_discovered_instagram_accounts()

        self.set_instagram_discovery_running(True)
        self.instagram_discovery_requested.emit(token)

    def set_instagram_discovery_running(
        self,
        running: bool,
    ) -> None:
        """Update discovery controls during a request."""
        self._instagram_discovery_running = running

        enabled = not running

        self.instagram_discover_button.setEnabled(enabled)
        self.instagram_user_token_input.setEnabled(enabled)

        self.instagram_user_token_visibility_button.setEnabled(
            enabled
        )

        self.instagram_account_selector.setEnabled(
            enabled and bool(self._discovered_instagram_accounts)
        )

    def set_discovered_instagram_accounts(
        self,
        accounts: list[DiscoveredInstagramAccount],
    ) -> None:
        """Populate discovery choices without changing publishing fields."""
        if (
            self.selected_destination()
            != PublishingDestination.INSTAGRAM
        ):
            return

        self.clear_discovered_instagram_accounts()

        self._discovered_instagram_accounts = list(accounts)

        for discovered in accounts:
            self.instagram_account_selector.addItem(
                (
                    f"@{discovered.username} "
                    f"({discovered.facebook_page_name})"
                ),
                discovered.instagram_user_id,
            )

        self.instagram_account_selector.setEnabled(
            not self._instagram_discovery_running
            and bool(accounts)
        )

    def _select_discovered_instagram_account(
        self,
        index: int,
    ) -> None:
        """Populate publishing fields after explicit account selection."""
        if (
            self.selected_destination()
            != PublishingDestination.INSTAGRAM
            or self._instagram_discovery_running
        ):
            return

        if index <= 0:
            if self._discovered_instagram_user_id is not None:
                self._reset_instagram_access_token()

            return

        account_index = index - 1

        if account_index >= len(self._discovered_instagram_accounts):
            return

        discovered = self._discovered_instagram_accounts[
            account_index
        ]

        self._applying_instagram_discovery = True

        try:
            self.instagram_user_id_input.setText(
                discovered.instagram_user_id
            )

            self.instagram_username_input.setText(
                discovered.username
            )

            self._reset_instagram_access_token()

            self.instagram_access_token_input.setText(
                discovered.access_token
            )

            self._discovered_instagram_user_id = (
                discovered.instagram_user_id
            )

        finally:
            self._applying_instagram_discovery = False

    def _instagram_account_selector_label(self) -> str:
        """Describe the saved Instagram account when unchanged."""
        config = self._saved_instagram_config

        if (
                config is not None
                and config.is_complete()
                and self.instagram_account_config() == config
        ):
            display_name = (
                    config.username or config.instagram_user_id
            )
            return f"Saved: {display_name}"

        return "Select discovered account..."

    def _update_instagram_account_selector_label(
            self,
            _text: str = "",
    ) -> None:
        """Refresh the saved account label without selecting a credential."""
        if self.instagram_account_selector.count() > 0:
            self.instagram_account_selector.setItemText(
                0,
                self._instagram_account_selector_label(),
            )

    def _reset_instagram_account_selection(self) -> None:
        """Reset the selector without applying another credential."""
        previous_state = (
            self.instagram_account_selector.blockSignals(True)
        )

        try:
            self.instagram_account_selector.setCurrentIndex(0)
        finally:
            self.instagram_account_selector.blockSignals(
                previous_state
            )

    def clear_discovered_instagram_accounts(self) -> None:
        """Discard temporary discovery results."""
        self._discovered_instagram_accounts.clear()

        previous_state = (
            self.instagram_account_selector.blockSignals(True)
        )

        try:
            self.instagram_account_selector.clear()

            self.instagram_account_selector.addItem(
                self._instagram_account_selector_label(),
                None,
            )
        finally:
            self.instagram_account_selector.blockSignals(
                previous_state
            )

        self.instagram_account_selector.setEnabled(False)

    def _reset_instagram_discovery(self) -> None:
        """Reset discovery state and remove its temporary credentials."""
        self._instagram_discovery_generation += 1
        self._instagram_user_token_restored = False

        self.instagram_user_token_visibility_button.reset_visibility()
        self.instagram_user_token_input.clear()

        self.clear_discovered_instagram_accounts()
        self.set_instagram_discovery_running(False)