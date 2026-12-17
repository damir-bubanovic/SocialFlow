"""Construct the AccountsPage master-detail layout."""
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)
from socialflow.modules.accounts.views.account_form import AccountForm
from socialflow.modules.accounts.views.account_list import AccountList
from socialflow.modules.accounts.views.account_status import AccountStatus
from socialflow.ui.icons import set_button_icon


@dataclass(frozen=True)
class AccountsLayoutWidgets:
    """References to the widgets constructed by the layout builder."""

    accounts_panel: QWidget
    accounts_heading: QLabel
    new_account_button: QPushButton
    details_panel: QWidget
    details_heading: QLabel
    accounts_splitter: QSplitter


def build_accounts_layout(
    parent: QWidget,
    *,
    account_list: AccountList,
    account_form: AccountForm,
    verify_button: QPushButton,
    account_status: AccountStatus,
    update_button: QPushButton,
    remove_button: QPushButton,
) -> AccountsLayoutWidgets:
    """Build the layout using the existing page-owned widgets."""
    # Left panel: account selection.
    accounts_panel = QWidget(parent)
    accounts_layout = QVBoxLayout(accounts_panel)
    accounts_layout.setContentsMargins(12, 12, 12, 12)
    accounts_layout.setSpacing(10)

    accounts_heading = QLabel("Accounts", accounts_panel)
    accounts_heading.setStyleSheet(
        "font-size: 16px; font-weight: 600;"
    )

    accounts_layout.addWidget(accounts_heading)
    accounts_layout.addWidget(account_list, 1)

    new_account_button = QPushButton(
        "New account",
        accounts_panel,
    )
    set_button_icon(new_account_button, "plus")
    accounts_layout.addWidget(new_account_button)

    # Right panel: selected account details and actions.
    details_panel = QWidget(parent)
    details_layout = QVBoxLayout(details_panel)
    details_layout.setContentsMargins(16, 12, 16, 12)
    details_layout.setSpacing(12)

    details_heading = QLabel(
        "Account details",
        details_panel,
    )
    details_heading.setStyleSheet(
        "font-size: 16px; font-weight: 600;"
    )

    details_layout.addWidget(details_heading)
    details_layout.addWidget(account_form)

    # Connection verification stays close to the credentials.
    details_layout.addWidget(verify_button)
    details_layout.addWidget(account_status)

    # Unused vertical space remains below the account information.
    details_layout.addStretch(1)

    # Account management actions.
    actions_layout = QHBoxLayout()
    actions_layout.setSpacing(10)

    update_button.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )

    remove_button.setSizePolicy(
        QSizePolicy.Policy.Preferred,
        QSizePolicy.Policy.Fixed,
    )

    actions_layout.addWidget(update_button, 1)
    actions_layout.addWidget(remove_button)

    details_layout.addLayout(actions_layout)

    # Resizable master-detail layout.
    accounts_splitter = QSplitter(
        Qt.Orientation.Horizontal,
        parent,
    )
    accounts_splitter.setChildrenCollapsible(False)
    accounts_splitter.setHandleWidth(6)

    accounts_splitter.addWidget(accounts_panel)
    accounts_splitter.addWidget(details_panel)

    accounts_splitter.setStretchFactor(0, 35)
    accounts_splitter.setStretchFactor(1, 65)

    accounts_panel.setMinimumWidth(220)
    details_panel.setMinimumWidth(400)

    layout = QVBoxLayout(parent)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.addWidget(accounts_splitter)

    accounts_splitter.setSizes([350, 650])

    return AccountsLayoutWidgets(
        accounts_panel=accounts_panel,
        accounts_heading=accounts_heading,
        new_account_button=new_account_button,
        details_panel=details_panel,
        details_heading=details_heading,
        accounts_splitter=accounts_splitter,
    )
