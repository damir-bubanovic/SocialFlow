from unittest.mock import Mock

import pytest

from PySide6.QtWidgets import QLineEdit

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)


USER_TOKEN = "secret-user-token"
PAGE_TOKEN = "secret-page-token"


def select_platform(
    form: AccountForm,
    destination: PublishingDestination,
) -> None:
    form.destination_input.setCurrentIndex(
        form.destination_input.findData(destination)
    )


def create_accounts() -> list[DiscoveredInstagramAccount]:
    return [
        DiscoveredInstagramAccount(
            instagram_user_id="987654321",
            username="test_instagram",
            facebook_page_id="123456789",
            facebook_page_name="Test Page",
            access_token=PAGE_TOKEN,
        ),
        DiscoveredInstagramAccount(
            instagram_user_id="111222333",
            username="second_instagram",
            facebook_page_id="444555666",
            facebook_page_name="Second Page",
            access_token="second-page-token",
        ),
    ]


def create_form(qtbot) -> AccountForm:
    form = AccountForm()
    qtbot.addWidget(form)

    select_platform(
        form,
        PublishingDestination.INSTAGRAM,
    )

    return form


def test_discovery_controls_follow_platform_visibility(qtbot) -> None:
    form = create_form(qtbot)
    form.show()

    widgets = (
        form.instagram_user_token_input,
        form.instagram_user_token_visibility_button,
        form.instagram_user_token_copy_button,
        form.instagram_discover_button,
        form.instagram_account_selector,
        form.instagram_user_token_label,
        form.instagram_account_selector_label,
    )

    assert all(widget.isVisible() for widget in widgets)

    for destination in (
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
    ):
        select_platform(form, destination)

        assert all(
            not widget.isVisible()
            for widget in widgets
        )


def test_discovery_user_token_is_masked(qtbot) -> None:
    form = create_form(qtbot)

    form.instagram_user_token_input.setText(USER_TOKEN)

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert not form.instagram_user_token_copy_button.isEnabled()

    form.instagram_user_token_visibility_button.click()

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Normal
    )

    assert form.instagram_user_token_copy_button.isEnabled()


def test_discovery_requests_user_token(qtbot) -> None:
    form = create_form(qtbot)

    form.instagram_user_id_input.setText("12345")
    form.restore_instagram_access_token("saved-page-token")

    form.instagram_user_token_input.setText(
        f"  {USER_TOKEN}  "
    )

    form.instagram_user_token_visibility_button.click()

    with qtbot.waitSignal(
        form.instagram_discovery_requested,
        timeout=1000,
    ) as signal:
        form.instagram_discover_button.click()

    assert signal.args == [USER_TOKEN]

    assert not form.instagram_discover_button.isEnabled()
    assert not form.instagram_user_token_input.isEnabled()
    assert not form.instagram_user_token_copy_button.isEnabled()

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert form.instagram_access_token() == "saved-page-token"
    assert form.instagram_user_id_input.text() == "12345"


@pytest.mark.parametrize("token", ["", " ", "\t"])
def test_empty_user_token_does_not_request_discovery(
    qtbot,
    token: str,
) -> None:
    form = create_form(qtbot)

    listener = Mock()
    form.instagram_discovery_requested.connect(listener)

    form.instagram_user_token_input.setText(token)
    form.instagram_discover_button.click()

    listener.assert_not_called()


def test_discovery_results_do_not_replace_saved_credentials(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.instagram_user_id_input.setText("12345")
    form.instagram_username_input.setText("saved_account")

    form.restore_instagram_access_token("saved-page-token")

    form.set_discovered_instagram_accounts(create_accounts())

    assert form.instagram_account_selector.count() == 3
    assert form.instagram_account_selector.currentIndex() == 0

    assert form.instagram_user_id_input.text() == "12345"
    assert form.instagram_username_input.text() == "saved_account"
    assert form.instagram_access_token() == "saved-page-token"

    assert form.take_instagram_access_token() == ""


def test_discovery_choices_are_disabled_until_request_finishes(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_instagram_discovery_running(True)
    form.set_discovered_instagram_accounts(create_accounts())

    assert not form.instagram_account_selector.isEnabled()

    form.set_instagram_discovery_running(False)

    assert form.instagram_account_selector.isEnabled()
    assert form.instagram_discover_button.isEnabled()
    assert form.instagram_user_token_input.isEnabled()


def test_selecting_discovered_account_populates_fields(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_discovered_instagram_accounts(create_accounts())

    form.instagram_account_selector.setCurrentIndex(2)

    assert form.instagram_account_config() == InstagramAccountConfig(
        instagram_user_id="111222333",
        username="second_instagram",
    )

    assert form.instagram_access_token() == "second-page-token"

    assert (
        form.instagram_access_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert form.instagram_account_selector.currentIndex() == 2

    assert (
        form.instagram_account_selector.itemData(2)
        == "111222333"
    )

    assert (
        "second-page-token"
        not in form.instagram_account_selector.itemText(2)
    )

    assert form.take_instagram_access_token() == "second-page-token"


def test_discovered_token_is_cleared_when_identity_changes(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_discovered_instagram_accounts(create_accounts())
    form.instagram_account_selector.setCurrentIndex(1)

    form.instagram_user_id_input.setText("999999999")

    assert form.instagram_access_token() == ""
    assert form.instagram_account_selector.currentIndex() == 0


def test_deselecting_account_clears_discovered_token(qtbot) -> None:
    form = create_form(qtbot)

    form.set_discovered_instagram_accounts(create_accounts())

    form.instagram_account_selector.setCurrentIndex(1)
    form.instagram_account_selector.setCurrentIndex(0)

    assert form.instagram_access_token() == ""


def test_manual_token_edit_resets_discovered_selection(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_discovered_instagram_accounts(create_accounts())
    form.instagram_account_selector.setCurrentIndex(1)

    form.instagram_access_token_input.setText(
        "manual-replacement-token"
    )

    assert form.instagram_account_selector.currentIndex() == 0

    assert (
        form.take_instagram_access_token()
        == "manual-replacement-token"
    )


def test_user_token_change_invalidates_discovery_results(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.instagram_user_token_input.setText(USER_TOKEN)
    form.set_discovered_instagram_accounts(create_accounts())

    generation = form.instagram_discovery_generation

    form.instagram_user_token_input.setText(
        "different-user-token"
    )

    assert form.instagram_discovery_generation > generation
    assert form.instagram_account_selector.count() == 1
    assert not form.instagram_account_selector.isEnabled()


@pytest.mark.parametrize(
    "reset_method",
    ["clear", "switch-platform", "load-account"],
)
def test_context_change_clears_discovery_credentials(
    qtbot,
    reset_method: str,
) -> None:
    form = create_form(qtbot)

    form.instagram_user_token_input.setText(USER_TOKEN)

    form.set_discovered_instagram_accounts(create_accounts())
    form.instagram_account_selector.setCurrentIndex(1)

    generation = form.instagram_discovery_generation

    if reset_method == "clear":
        form.clear()

    elif reset_method == "switch-platform":
        select_platform(
            form,
            PublishingDestination.FACEBOOK,
        )

    else:
        form.set_account(
            Account(
                name="Another Instagram account",
                destination=PublishingDestination.INSTAGRAM,
                instagram_config=InstagramAccountConfig(
                    instagram_user_id="33333",
                    username="another_account",
                ),
            )
        )

    assert form.instagram_user_token_input.text() == ""
    assert form.instagram_access_token() == ""

    assert form.instagram_account_selector.count() == 1
    assert not form.instagram_account_selector.isEnabled()

    assert form.instagram_discovery_generation > generation

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )


def test_discovery_results_ignored_for_other_platforms(qtbot) -> None:
    form = create_form(qtbot)

    select_platform(
        form,
        PublishingDestination.WORDPRESS,
    )

    form.set_discovered_instagram_accounts(create_accounts())

    assert form.instagram_account_selector.count() == 1
    assert form.instagram_access_token() == ""


def test_discovery_credentials_are_not_in_account_model(qtbot) -> None:
    form = create_form(qtbot)

    form.instagram_user_token_input.setText(USER_TOKEN)

    form.set_discovered_instagram_accounts(create_accounts())
    form.instagram_account_selector.setCurrentIndex(1)

    account = form.account()

    assert USER_TOKEN not in repr(account)
    assert PAGE_TOKEN not in repr(account)

    assert form.take_instagram_access_token() == PAGE_TOKEN

    assert form.instagram_user_token_input.text() == ""
    assert form.instagram_access_token() == ""
    assert form.instagram_account_selector.count() == 1

def test_restored_user_token_is_masked_and_not_resaved(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.instagram_user_id_input.setText("12345")
    form.restore_instagram_access_token("saved-publishing-token")

    form.restore_instagram_user_access_token(USER_TOKEN)

    assert form.instagram_user_access_token() == USER_TOKEN
    assert form.instagram_user_access_token_for_save() == ""

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert not form.instagram_user_token_copy_button.isEnabled()

    assert (
        form.instagram_access_token()
        == "saved-publishing-token"
    )

    form.instagram_user_token_input.setText("replacement-user-token")

    assert (
        form.instagram_user_access_token_for_save()
        == "replacement-user-token"
    )

    assert (
        form.instagram_access_token()
        == "saved-publishing-token"
    )


def test_changing_user_token_discards_selected_discovery_token(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.instagram_user_token_input.setText(USER_TOKEN)
    form.set_discovered_instagram_accounts(create_accounts())
    form.instagram_account_selector.setCurrentIndex(1)

    assert form.instagram_access_token() == PAGE_TOKEN

    form.instagram_user_token_input.setText("replacement-user-token")

    assert form.instagram_access_token() == ""
    assert form.instagram_account_selector.count() == 1
    assert not form.instagram_account_selector.isEnabled()


def test_restored_user_token_is_cleared_on_platform_change(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.restore_instagram_user_access_token(USER_TOKEN)
    form.instagram_user_token_visibility_button.click()

    select_platform(form, PublishingDestination.FACEBOOK)
    select_platform(form, PublishingDestination.INSTAGRAM)

    assert form.instagram_user_access_token() == ""

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert not form.instagram_user_token_copy_button.isEnabled()

    form.instagram_user_token_input.setText("new-user-token")

    assert (
        form.instagram_user_access_token_for_save()
        == "new-user-token"
    )



def test_saved_instagram_account_label_survives_discovery_reset(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_account(
        Account(
            name="Instagram Account",
            destination=PublishingDestination.INSTAGRAM,
            instagram_config=InstagramAccountConfig(
                instagram_user_id="12345",
                username="saved_account",
            ),
        )
    )

    selector = form.instagram_account_selector

    assert selector.currentText() == "Saved: saved_account"
    assert selector.itemData(0) is None
    assert not selector.isEnabled()

    form.restore_instagram_user_access_token(USER_TOKEN)
    form.restore_instagram_access_token(PAGE_TOKEN)
    form.clear_discovered_instagram_accounts()

    assert selector.currentText() == "Saved: saved_account"
    assert selector.count() == 1
    assert form.instagram_access_token() == PAGE_TOKEN


def test_unsaved_instagram_identity_is_not_labelled_saved(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_account(
        Account(
            name="Instagram Account",
            destination=PublishingDestination.INSTAGRAM,
            instagram_config=InstagramAccountConfig(
                instagram_user_id="12345",
                username="saved_account",
            ),
        )
    )

    selector = form.instagram_account_selector

    form.instagram_username_input.setText("changed_account")

    assert selector.currentText() == "Select discovered account..."

    form.instagram_username_input.setText("saved_account")

    assert selector.currentText() == "Saved: saved_account"

    form.set_discovered_instagram_accounts(create_accounts())
    selector.setCurrentIndex(1)

    assert selector.itemText(0) == "Select discovered account..."
    assert selector.currentIndex() == 1
    assert form.instagram_access_token() == PAGE_TOKEN


def test_saved_instagram_account_label_cleared_for_new_account(
    qtbot,
) -> None:
    form = create_form(qtbot)

    form.set_account(
        Account(
            name="Instagram Account",
            destination=PublishingDestination.INSTAGRAM,
            instagram_config=InstagramAccountConfig(
                instagram_user_id="12345",
                username="saved_account",
            ),
        )
    )

    form.clear()
    select_platform(form, PublishingDestination.INSTAGRAM)

    assert (
        form.instagram_account_selector.currentText()
        == "Select discovered account..."
    )