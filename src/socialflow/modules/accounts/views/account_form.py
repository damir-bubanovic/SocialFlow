from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QWidget,
    QLabel,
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
from socialflow.ui.icons import set_button_icon


class AccountForm(QWidget):
    """Form for entering a publishing account."""
    facebook_discovery_requested = Signal(str)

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
        self.instagram_access_token_input.setEchoMode(
            QLineEdit.EchoMode.Password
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

        self.instagram_user_id_label = QLabel(
            "Instagram User ID", self
        )
        self.instagram_username_label = QLabel(
            "Instagram username", self
        )
        self.instagram_access_token_label = QLabel(
            "Access token", self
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
            self.instagram_access_token_input,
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
        self.clear_discovered_facebook_pages()
        self._reset_facebook_user_token()
        self.set_facebook_discovery_running(False)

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
        self.instagram_access_token_input.clear()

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
        self.clear_discovered_facebook_pages()
        self._reset_facebook_user_token()
        self.set_facebook_discovery_running(False)

        self.name_input.clear()
        self.destination_input.setCurrentIndex(0)

        self.wordpress_site_url_input.clear()
        self.wordpress_username_input.clear()
        self.facebook_page_id_input.clear()
        self.facebook_page_name_input.clear()
        self.instagram_user_id_input.clear()
        self.instagram_username_input.clear()
        self.instagram_access_token_input.clear()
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
            self.instagram_access_token_input.clear()

        for widget in (
            self.instagram_user_id_label,
            self.instagram_user_id_input,
            self.instagram_username_label,
            self.instagram_username_input,
            self.instagram_access_token_label,
            self.instagram_access_token_input,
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