
from unittest.mock import Mock

from PySide6.QtWidgets import QDialog, QLabel, QLineEdit

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.facebook.models.discovered_facebook_page import (
    DiscoveredFacebookPage,
)
from socialflow.modules.facebook.models.facebook_page import (
    FacebookPage,
)
from socialflow.modules.accounts.models.facebook_page_config import (
    FacebookPageConfig,
)


def select_facebook(form: AccountForm) -> None:
    index = form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )
    form.destination_input.setCurrentIndex(index)


def create_pages() -> list[DiscoveredFacebookPage]:
    return [
        DiscoveredFacebookPage(
            page=FacebookPage(id="123", name="First Page"),
            access_token="first-secret-page-token",
        ),
        DiscoveredFacebookPage(
            page=FacebookPage(id="456", name="Second Page"),
            access_token="second-secret-page-token",
        ),
    ]


def test_discovery_controls_visible_for_facebook(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    select_facebook(form)

    assert form.facebook_user_token_input.isVisible()
    assert form.facebook_discover_button.isVisible()
    assert form.facebook_page_selector.isVisible()


def test_discovery_controls_hidden_for_wordpress(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    form.destination_input.setCurrentIndex(index)

    assert not form.facebook_user_token_input.isVisible()
    assert not form.facebook_discover_button.isVisible()
    assert not form.facebook_page_selector.isVisible()


def test_user_token_is_masked(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    assert (
        form.facebook_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )


def test_discovery_emits_token_and_retains_it_masked(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)

    listener = Mock()
    form.facebook_discovery_requested.connect(listener)

    form.facebook_user_token_input.setText(
        "sensitive-user-token"
    )

    form.facebook_user_token_visibility_button.click()

    assert (
        form.facebook_user_token_input.echoMode()
        == QLineEdit.EchoMode.Normal
    )

    form.facebook_discover_button.click()

    listener.assert_called_once_with("sensitive-user-token")

    assert (
        form.facebook_user_token_input.text()
        == "sensitive-user-token"
    )

    assert (
        form.facebook_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert not form.facebook_discover_button.isEnabled()
    assert not form.facebook_user_token_input.isEnabled()
    assert not form.facebook_user_token_visibility_button.isEnabled()

    form.set_facebook_discovery_running(False)

    assert form.facebook_discover_button.isEnabled()
    assert form.facebook_user_token_input.isEnabled()
    assert form.facebook_user_token_visibility_button.isEnabled()
    assert (
        form.facebook_user_token_input.text()
        == "sensitive-user-token"
    )


def test_empty_token_does_not_request_discovery(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    listener = Mock()
    form.facebook_discovery_requested.connect(listener)

    form.facebook_discover_button.click()

    listener.assert_not_called()


def test_discovered_pages_populate_selector(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())

    assert form.facebook_page_selector.count() == 3
    assert form.facebook_page_selector.itemText(1) == "First Page"
    assert form.facebook_page_selector.itemText(2) == "Second Page"
    assert form.facebook_page_selector.isEnabled()


def test_selecting_page_populates_configuration(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(2)

    assert form.facebook_page_id_input.text() == "456"
    assert form.facebook_page_name_input.text() == "Second Page"
    assert (
        form.selected_facebook_page_token()
        == "second-secret-page-token"
    )


def test_clear_discards_discovered_page_tokens(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    form.clear()

    assert form.selected_facebook_page_token() == ""
    assert form.facebook_page_selector.count() == 1
    assert not form.facebook_page_selector.isEnabled()


def test_switching_accounts_discards_page_tokens(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    form.set_account(
        Account(
            name="WordPress Account",
            destination=PublishingDestination.WORDPRESS,
        )
    )

    assert form.selected_facebook_page_token() == ""
    assert form.facebook_page_selector.count() == 1


def test_discovered_page_tokens_not_in_account_model(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)
    form.name_input.setText("Facebook Account")

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    account = form.account()

    assert account.facebook_config is not None
    assert account.facebook_config.page_id == "123"
    assert account.facebook_config.page_name == "First Page"
    assert "first-secret-page-token" not in repr(account)



def test_manual_page_id_change_invalidates_selected_token(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    assert form.selected_facebook_page_token() == (
        "first-secret-page-token"
    )

    form.facebook_page_id_input.setText("different-page-id")

    assert form.selected_facebook_page_token() == ""


def test_page_name_change_preserves_selected_token(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    form.facebook_page_name_input.setText("Renamed Page")

    assert form.selected_facebook_page_token() == (
        "first-secret-page-token"
    )


def test_selecting_another_page_replaces_token(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_discovered_facebook_pages(create_pages())

    form.facebook_page_selector.setCurrentIndex(1)
    assert form.selected_facebook_page_token() == (
        "first-secret-page-token"
    )

    form.facebook_page_selector.setCurrentIndex(2)

    assert form.facebook_page_id_input.text() == "456"
    assert form.selected_facebook_page_token() == (
        "second-secret-page-token"
    )


def test_switching_away_from_facebook_discards_tokens(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)
    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)

    assert form.selected_facebook_page_token() == (
        "first-secret-page-token"
    )

    index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    form.destination_input.setCurrentIndex(index)

    assert form.selected_facebook_page_token() == ""
    assert form.facebook_page_selector.count() == 1
    assert not form.facebook_page_selector.isEnabled()


def test_switching_away_clears_temporary_user_token(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)
    form.facebook_user_token_input.setText(
        "temporary-user-token"
    )

    index = form.destination_input.findData(
        PublishingDestination.INSTAGRAM
    )
    form.destination_input.setCurrentIndex(index)

    assert form.facebook_user_token_input.text() == ""

def test_facebook_help_follows_platform_visibility(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    labels = (
        form.facebook_user_token_label,
        form.facebook_page_selector_label,
        form.facebook_page_id_label,
        form.facebook_page_name_label,
    )

    for index in range(form.destination_input.count()):
        form.destination_input.setCurrentIndex(index)

        is_facebook = (
            form.selected_destination() == PublishingDestination.FACEBOOK
        )

        for label in labels:
            assert label.help_button.isVisible() == is_facebook
            assert "Click for details." in label.help_button.toolTip()


def test_facebook_user_token_help_preserves_discovered_credentials(qtbot):
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    select_facebook(form)

    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)
    form.facebook_user_token_input.setText("test-user-secret")

    token_before = form.selected_facebook_page_token()

    button = form.facebook_user_token_label.help_button
    button.click()

    dialog = button.findChild(QDialog)
    assert dialog is not None

    details = dialog.findChild(QLabel).text()

    assert "long-lived user token" in details
    assert "pages_manage_posts" in details
    assert "graph.facebook.com" in details
    assert "User Token" in details
    assert "both expiration dates" in details
    assert "test-user-secret" not in details
    assert token_before
    assert token_before not in details

    dialog.reject()

    assert form.facebook_user_token_input.text() == "test-user-secret"
    assert form.selected_facebook_page_token() == token_before

    assert (
        form.facebook_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert form.facebook_page_id_input.text() == "123"
    assert form.facebook_page_name_input.text() == "First Page"

def test_loading_saved_facebook_page_restores_selection(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)
    form.set_discovered_facebook_pages(create_pages())
    form.facebook_page_selector.setCurrentIndex(1)
    form.facebook_user_token_input.setText("temporary-user-token")

    account = Account(
        name="Saved Facebook account",
        destination=PublishingDestination.FACEBOOK,
        facebook_config=FacebookPageConfig(
            page_id="789",
            page_name="Saved Test Page",
        ),
    )

    form.set_account(account)

    assert form.facebook_page_selector.count() == 1
    assert (
        form.facebook_page_selector.currentText()
        == "Saved: Saved Test Page"
    )
    assert form.facebook_page_selector.currentData() is None
    assert not form.facebook_page_selector.isEnabled()
    assert form.facebook_page_id_input.text() == "789"
    assert form.facebook_page_name_input.text() == "Saved Test Page"
    assert form.selected_facebook_page_token() == ""
    assert form.facebook_user_token_input.text() == ""

    form.set_discovered_facebook_pages(create_pages())

    assert (
        form.facebook_page_selector.itemText(0)
        == "Select discovered Page..."
    )
    assert form.facebook_page_selector.count() == 3
    assert form.facebook_page_selector.isEnabled()

    form.facebook_page_selector.setCurrentIndex(2)

    assert form.facebook_page_config().page_id == "456"
    assert (
        form.selected_facebook_page_token()
        == "second-secret-page-token"
    )


def test_loading_saved_facebook_page_without_name_uses_id(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    form.set_account(
        Account(
            name="Facebook account",
            destination=PublishingDestination.FACEBOOK,
            facebook_config=FacebookPageConfig(
                page_id="789",
                page_name="",
            ),
        )
    )

    assert form.facebook_page_selector.currentText() == "Saved: 789"
    assert not form.facebook_page_selector.isEnabled()

    form.clear()
    select_facebook(form)

    assert (
        form.facebook_page_selector.currentText()
        == "Select discovered Page..."
    )
    assert form.selected_facebook_page_token() == ""

def test_clear_resets_user_token_visibility(qtbot) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)

    form.facebook_user_token_input.setText(
        "temporary-user-token"
    )
    form.facebook_user_token_visibility_button.click()

    form.clear()

    assert form.facebook_user_token_input.text() == ""
    assert (
        form.facebook_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert (
        form.facebook_user_token_visibility_button.toolTip()
        == "Show access token"
    )

def test_facebook_copy_button_follows_platform_visibility(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)
    form.show()

    select_facebook(form)

    assert form.facebook_user_token_copy_button.isVisible()

    index = form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )

    form.destination_input.setCurrentIndex(index)

    assert not form.facebook_user_token_copy_button.isVisible()


def test_facebook_copy_button_follows_token_visibility(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)

    form.restore_facebook_user_access_token(
        "saved-user-token"
    )

    copy_button = form.facebook_user_token_copy_button

    assert not copy_button.isEnabled()

    form.facebook_user_token_visibility_button.click()

    assert copy_button.isEnabled()

    form.clear()

    assert not copy_button.isEnabled()


def test_facebook_discovery_disables_copy_button(
    qtbot,
) -> None:
    form = AccountForm()
    qtbot.addWidget(form)

    select_facebook(form)

    form.restore_facebook_user_access_token(
        "test-user-token"
    )

    form.facebook_user_token_visibility_button.click()

    assert form.facebook_user_token_copy_button.isEnabled()

    form.facebook_discover_button.click()

    assert not form.facebook_user_token_copy_button.isEnabled()

    form.set_facebook_discovery_running(False)

    # Discovery restores the masked state.
    # The token must be revealed again before copying.
    assert not form.facebook_user_token_copy_button.isEnabled()

    form.facebook_user_token_visibility_button.click()

    assert form.facebook_user_token_copy_button.isEnabled()