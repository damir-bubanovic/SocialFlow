

from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount


from .helpers import (
    InMemoryAccountRepository, create_accounts_page, select_platform,
)


def test_accounts_page_clears_form_after_adding_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Instagram")
    select_platform(page, PublishingDestination.INSTAGRAM)

    page.account_form.add_button.click()

    assert page.account_form.name_input.text() == ""
    assert page.account_form.selected_destination() is None
    assert (
        page.account_form.destination_input.currentText()
        == "Select platform..."
    )


def test_accounts_page_loads_selected_account_into_form(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow WordPress")
    select_platform(page, PublishingDestination.WORDPRESS)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    assert page.account_form.name_input.text() == "SocialFlow WordPress"
    assert (
        page.account_form.selected_destination()
        == PublishingDestination.WORDPRESS
    )


def test_accounts_page_starts_with_empty_form_when_accounts_exist(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    repository.add(
        Account(
            name="Persisted Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    assert page.account_list.count() == 1
    assert page.account_form.name_input.text() == ""
    assert page.account_list.selected_account() is None
    assert not page.update_button.isEnabled()
    assert not page.remove_button.isEnabled()


def test_accounts_page_clears_form_after_updating_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Main Facebook")
    page.update_button.click()

    assert page.account_list.count() == 1
    assert page.account_list.item(0).text() == "Main Facebook - Facebook"
    assert page.account_form.name_input.text() == ""
    assert page.account_list.selected_account() is None
    assert not page.update_button.isEnabled()
    assert not page.remove_button.isEnabled()


def test_accounts_page_clears_form_after_removing_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    page.remove_button.click()

    assert page.account_list.count() == 0
    assert page.account_form.name_input.text() == ""
    assert page.account_list.selected_account() is None
    assert not page.update_button.isEnabled()
    assert not page.remove_button.isEnabled()


def test_accounts_page_requires_platform_before_adding(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("No Platform")
    page.account_form.add_button.click()

    assert page.account_list.count() == 0
    assert page.account_status.property("status") == "error"
    assert page.account_form.selected_destination() is None


def test_accounts_page_starts_in_new_account_mode(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert page.details_heading.text() == "New account"
    assert page.account_list.selected_account() is None
    assert page.account_form.add_button.isVisibleTo(page)
    assert page.update_button.isHidden()
    assert page.remove_button.isHidden()
    assert page.verify_button.isHidden()


def test_accounts_page_enters_edit_mode_when_account_selected(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    assert page.details_heading.text() == "Edit account"
    assert page.account_form.name_input.text() == "Main Facebook"
    assert page.account_form.selected_destination() == PublishingDestination.FACEBOOK
    assert page.account_form.add_button.isHidden()
    assert not page.update_button.isHidden()
    assert not page.remove_button.isHidden()
    assert not page.verify_button.isHidden()


def test_new_account_button_clears_selected_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    assert page.details_heading.text() == "Edit account"

    page.new_account_button.click()

    assert page.account_list.selected_account() is None
    assert page.details_heading.text() == "New account"
    assert page.account_form.name_input.text() == ""
    assert page.account_form.selected_destination() is None
    assert not page.account_form.add_button.isHidden()
    assert page.update_button.isHidden()
    assert page.remove_button.isHidden()
    assert page.verify_button.isHidden()


def test_accounts_page_can_switch_between_new_and_edit_modes(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    assert page.details_heading.text() == "Edit account"

    page.new_account_button.click()
    assert page.details_heading.text() == "New account"

    page.account_list.setCurrentRow(0)

    assert page.details_heading.text() == "Edit account"
    assert page.account_form.name_input.text() == "Main Facebook"
    assert page.account_form.selected_destination() == PublishingDestination.FACEBOOK
    assert page.account_form.add_button.isHidden()
