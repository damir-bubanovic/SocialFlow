import pytest
from PySide6.QtCore import QSize

from socialflow.ui.icons import get_icon
from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.wordpress_connection_config import (
    WordPressConnectionConfig,
)
from socialflow.ui.widgets import PasswordVisibilityButton


def test_account_form_contains_expected_controls(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    assert isinstance(form.name_input, QLineEdit)
    assert isinstance(form.destination_input, QComboBox)
    assert isinstance(form.add_button, QPushButton)


def test_account_form_defaults_to_no_platform(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    assert form.selected_destination() is None
    assert form.destination_input.currentText() == "Select platform..."


def test_account_form_returns_account(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.name_input.setText("SocialFlow Instagram")
    form.destination_input.setCurrentIndex(
        form.destination_input.findData(PublishingDestination.INSTAGRAM)
    )

    account = form.account()

    assert isinstance(account, Account)
    assert account.name == "SocialFlow Instagram"
    assert account.destination == PublishingDestination.INSTAGRAM

def test_account_form_can_be_cleared(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.name_input.setText("SocialFlow Instagram")
    form.destination_input.setCurrentIndex(1)

    form.clear()

    assert form.name_input.text() == ""
    assert form.selected_destination() is None
    assert form.destination_input.currentText() == "Select platform..."

def test_account_form_can_load_account(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    account = Account(
        name="SocialFlow WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    form.set_account(account)

    assert form.name_input.text() == "SocialFlow WordPress"
    assert (
        form.selected_destination()
        == PublishingDestination.WORDPRESS
    )


from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.modules.accounts.views.account_form import AccountForm


def test_wordpress_fields_are_hidden_for_facebook(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    assert not form.wordpress_site_url_input.isVisible()
    assert not form.wordpress_username_input.isVisible()


def test_wordpress_fields_are_visible_for_wordpress(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    form.destination_input.setCurrentIndex(index)

    assert form.wordpress_site_url_input.isVisible()
    assert form.wordpress_username_input.isVisible()


def test_wordpress_connection_config_normalizes_input(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_site_url_input.setText(
        "  https://example.com/  "
    )
    form.wordpress_username_input.setText("  admin  ")

    config = form.wordpress_connection_config()

    assert config.site_url == "https://example.com"
    assert config.username == "admin"


def test_account_form_clear_resets_wordpress_fields(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_site_url_input.setText(
        "https://example.com"
    )
    form.wordpress_username_input.setText("admin")

    form.clear()

    assert form.wordpress_site_url_input.text() == ""
    assert form.wordpress_username_input.text() == ""


def test_wordpress_application_password_is_masked(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    assert (
        form.wordpress_application_password_input.echoMode()
        == QLineEdit.EchoMode.Password
    )


def test_wordpress_application_password_is_readable_by_form(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_application_password_input.setText(
        "test-application-password"
    )

    assert (
        form.wordpress_application_password()
        == "test-application-password"
    )


def test_wordpress_application_password_is_cleared(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_application_password_input.setText(
        "test-application-password"
    )

    form.clear()

    assert form.wordpress_application_password() == ""


def test_wordpress_application_password_is_hidden_for_facebook(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    assert not form.wordpress_application_password_input.isVisible()


def test_wordpress_application_password_is_visible_for_wordpress(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    form.destination_input.setCurrentIndex(index)

    assert form.wordpress_application_password_input.isVisible()


def test_account_form_restores_wordpress_settings_and_clears_password(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    wordpress_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    form.set_account(wordpress_account)

    assert form.name_input.text() == "My WordPress"
    assert form.wordpress_site_url_input.text() == "https://example.com"
    assert form.wordpress_username_input.text() == "admin"

    # Simulate an application password entered during editing.
    form.wordpress_application_password_input.setText("secret-password")

    facebook_account = Account(
        name="My Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    form.set_account(facebook_account)

    assert form.wordpress_site_url_input.text() == ""
    assert form.wordpress_username_input.text() == ""
    assert form.wordpress_application_password_input.text() == ""

    # Selecting WordPress again restores only its non-secret settings.
    form.set_account(wordpress_account)

    assert form.wordpress_site_url_input.text() == "https://example.com"
    assert form.wordpress_username_input.text() == "admin"
    assert form.wordpress_application_password_input.text() == ""

def test_account_form_uses_reusable_visibility_button(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)

    assert isinstance(
        form.password_visibility_button,
        PasswordVisibilityButton,
    )
    assert form.password_visibility_button.text() == ""
    assert not form.password_visibility_button.icon().isNull()


def test_account_form_clear_resets_password_visibility(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_application_password_input.setText("test-secret")
    form.password_visibility_button.click()

    form.clear()

    assert form.wordpress_application_password() == ""
    assert (
        form.wordpress_application_password_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert form.password_visibility_button.toolTip() == "Show password"
    assert form.password_visibility_button.text() == ""


def test_loading_account_resets_password_visibility(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)

    form.wordpress_application_password_input.setText("test-secret")
    form.password_visibility_button.click()

    form.set_account(
        Account(
            name="WordPress account",
            destination=PublishingDestination.WORDPRESS,
        )
    )

    assert form.wordpress_application_password() == ""
    assert (
        form.wordpress_application_password_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert form.password_visibility_button.toolTip() == "Show password"
    assert form.password_visibility_button.text() == ""


def test_switching_platform_resets_password_visibility(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)

    wordpress_index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    facebook_index = form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )

    form.destination_input.setCurrentIndex(wordpress_index)
    form.wordpress_application_password_input.setText("test-secret")
    form.password_visibility_button.click()

    form.destination_input.setCurrentIndex(facebook_index)
    form.destination_input.setCurrentIndex(wordpress_index)

    assert (
        form.wordpress_application_password_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert form.password_visibility_button.toolTip() == "Show password"
    assert form.password_visibility_button.text() == ""

@pytest.mark.parametrize(
    ("button_name", "icon_name", "expected_text"),
    [
        ("add_button", "user-plus", "Create account"),
        ("facebook_discover_button", "search", "Discover Pages"),
    ],
)
def test_account_form_action_button_icons(
    qtbot,
    button_name,
    icon_name,
    expected_text,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    button = getattr(form, button_name)
    expected_size = QSize(18, 18)

    assert not button.icon().isNull()
    assert button.iconSize() == expected_size
    assert button.text() == expected_text
    assert (
        button.icon().pixmap(expected_size).toImage()
        == get_icon(icon_name).pixmap(expected_size).toImage()
    )

def test_common_account_help_is_available_for_all_platforms(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    for index in range(form.destination_input.count()):
        form.destination_input.setCurrentIndex(index)

        assert form.name_label.help_button.isVisible()
        assert form.platform_label.help_button.isVisible()


def test_wordpress_help_follows_platform_visibility_and_edit_mode(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    labels = (
        form.wordpress_site_url_label,
        form.wordpress_username_label,
        form.wordpress_password_label,
    )

    for index in range(form.destination_input.count()):
        form.destination_input.setCurrentIndex(index)

        is_wordpress = (
            form.selected_destination()
            == PublishingDestination.WORDPRESS
        )

        for label in labels:
            assert label.help_button.isVisible() == is_wordpress
            assert label.help_button.toolTip()

    form.set_account(
        Account(
            name="My WordPress",
            destination=PublishingDestination.WORDPRESS,
        )
    )

    assert all(
        label.help_button.isVisible()
        for label in labels
    )

    form.clear()

    assert all(
        not label.help_button.isVisible()
        for label in labels
    )


def test_wordpress_password_help_does_not_change_credentials(qtbot):
    from PySide6.QtWidgets import QDialog, QLabel

    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    form.destination_input.setCurrentIndex(
        form.destination_input.findData(
            PublishingDestination.WORDPRESS
        )
    )

    form.wordpress_application_password_input.setText("test-secret")

    button = form.wordpress_password_label.help_button
    button.click()

    dialog = button.findChild(QDialog)
    assert dialog is not None

    details = dialog.findChild(QLabel).text()

    assert "Add New Application Password" in details
    assert "Do not enter your normal WordPress login password" in details
    assert "test-secret" not in details

    dialog.reject()

    assert form.wordpress_application_password() == "test-secret"

    assert (
        form.wordpress_application_password_input.echoMode()
        == QLineEdit.EchoMode.Password
    )