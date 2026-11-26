from PySide6.QtWidgets import QPushButton
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter


from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus


from .helpers import create_accounts_page


def test_accounts_page_contains_form_and_list(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert isinstance(page.account_form, AccountForm)
    assert isinstance(page.account_list, AccountList)


def test_accounts_page_contains_account_status(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert isinstance(page.account_status, AccountStatus)


def test_accounts_page_contains_remove_button(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert isinstance(page.remove_button, QPushButton)
    assert page.remove_button.text() == "Remove account"


def test_accounts_page_contains_update_button(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert isinstance(page.update_button, QPushButton)
    assert page.update_button.text() == "Save changes"


def test_accounts_page_uses_horizontal_splitter(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert isinstance(page.accounts_splitter, QSplitter)
    assert (
        page.accounts_splitter.orientation()
        == Qt.Orientation.Horizontal
    )

    assert page.accounts_splitter.widget(0) is page.accounts_panel
    assert page.accounts_splitter.widget(1) is page.details_panel


def test_accounts_page_places_list_in_left_panel(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert page.account_list.parentWidget() is page.accounts_panel
    assert page.accounts_heading.text() == "Accounts"


def test_accounts_page_places_details_in_right_panel(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert page.account_form.parentWidget() is page.details_panel
    assert page.verify_button.parentWidget() is page.details_panel
    assert page.account_status.parentWidget() is page.details_panel
    assert page.update_button.parentWidget() is page.details_panel
    assert page.remove_button.parentWidget() is page.details_panel

    assert page.details_heading.text() == "New account"


def test_accounts_page_splitter_does_not_collapse_panels(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert not page.accounts_splitter.childrenCollapsible()
    assert page.accounts_panel.minimumWidth() == 220
    assert page.details_panel.minimumWidth() == 400
